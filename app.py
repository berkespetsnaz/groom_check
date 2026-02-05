import os
import json
import base64
from flask import Flask, request, jsonify, send_from_directory
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__, static_folder='static')

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# Define the grooming rules
MALE_RULES = {
    "hair_length": "hair must not exceed 3 cm",
    "beard": "must be clean-shaven",
    "tie": "must be worn and properly aligned",
    "epaulettes": "must be worn",
    "jacket": "must be worn and ironed",
    "vest": "must be present",
    "belt": "must be present",
    "trousers": "must be present and ironed",
    "shoes": "must be clean and appropriate"
}

FEMALE_RULES = {
    "hair_short_length": "if hair is short, maximum length at neck level",
    "hair_long_style": "if hair is long, must be styled as a ballerina bun",
    "cap": "must be worn",
    "makeup": "must be natural",
    "scarf": "scarf can be present or absent - both acceptable",
    "epaulettes": "must be worn on jacket",
    "jacket": "red or grey jacket acceptable, must be worn and ironed",
    "uniform_bottom": "can be red dress, grey dress, grey skirt with red vest, or grey trousers with red vest - all acceptable",
    "belt": "belt should be present if visible, can be red or grey",
    "skirt_dress_length": "if wearing dress or skirt, length must be at knee level",
    "shoes": "must be appropriate, red or neutral color acceptable"
}

def create_prompt(rules_dict, gender_type):
    """Create the prompt for OpenAI GPT-4o-mini."""
    rules_text = "\n".join([f"* `{key}`: {value}" for key, value in rules_dict.items()])
    
    hair_instructions = ""
    uniform_instructions = ""
    
    if gender_type == "female":
        hair_instructions = """
### CRITICAL - Hair Rules (ONLY ONE APPLIES):
* Step 1: Determine if hair is SHORT (at or above shoulders) OR LONG (clearly below shoulders)
* Step 2a: If SHORT hair → Check `hair_short_length` for compliance, ALWAYS set `hair_long_style` = "n/a"
* Step 2b: If LONG hair → Check `hair_long_style` for compliance, ALWAYS set `hair_short_length` = "n/a"
* NEVER mark both as "false" or both with actual values - one MUST be "n/a"
* Hair at shoulder level or above = SHORT
* Hair below shoulders = LONG
"""
        uniform_instructions = """
### IMPORTANT - Female Uniform Variations (All Acceptable):
* VARIATION 1: Red jacket + Grey trousers + Red vest (optional scarf)
* VARIATION 2: Grey jacket + Grey dress (with red accents, optional scarf)
* VARIATION 3: Red jacket + Red dress (with scarf)
* VARIATION 4: Red jacket + Grey skirt + Red vest (optional scarf)
* All variations are acceptable - do NOT mark as false just because it's a different variation
* Jacket color: Red OR Grey both acceptable
* Bottom: Dress OR Skirt OR Trousers all acceptable
* Scarf: Can be present or absent - both are acceptable
* Belt color: Red OR Grey both acceptable

### IMPORTANT - Skirt/Dress Length Rule (Conditional):
* If wearing TROUSERS/PANTS: Set `skirt_dress_length` to "n/a" (not applicable)
* If wearing DRESS or SKIRT: Check that length is at knee level
* Only check skirt_dress_length when actually wearing a dress or skirt
"""
    
    prompt = f"""You are analyzing an image of an airline cabin crew member to check uniform and grooming compliance.

The person in the image appears to be: {gender_type}

Validate the appearance against ONLY these rules for {gender_type} Cabin Crew:
{rules_text}
{hair_instructions}
{uniform_instructions}

### Specific Guidance for Common Elements:
* HAIR: Look at actual hair length. Hair above shoulders or at shoulder level = SHORT. Hair clearly below shoulders = LONG.
* EPAULETTES: Small shoulder decorations/badges on the jacket shoulders. If jacket has shoulder decorations visible = "true". Only mark "false" if jacket clearly has NO epaulettes.
* BELT: If wearing trousers and belt is not clearly visible or hidden under vest/jacket = mark "uncertain" (NOT false). Only mark "false" if you can clearly see NO belt is worn when it should be visible.
* SCARF: Can be present or absent - both acceptable, so should typically be "true"

### Critical Instructions for Visibility:
* You MUST be able to clearly see an element in the image to mark it as "true" or "false"
* If an element is NOT visible in the image (e.g., shoes are cut off, belt is hidden by vest) → mark it "uncertain"
* If an element is partially visible but you cannot make a reliable judgment → mark it "uncertain"
* NEVER assume an element passes if you cannot see it clearly
* Examples:
  - If shoes are not in the frame → shoes = "uncertain"
  - If belt is hidden by vest or jacket → belt = "uncertain"
  - If skirt_dress_length is cut off or obscured → skirt_dress_length = "uncertain"
  - If belt is hidden by jacket → belt = "uncertain"
  - If you can only see upper body → trousers/dress/skirt/shoes/belt = "uncertain"

### Decision logic:
* Count the number of parameters marked as "false"
* If 1 or 2 parameters are "false" → overall_result = "uncertain"
* If 3 or more parameters are "false" → overall_result = "false"
* If none are "false" but **at least one** is "uncertain" → overall_result = "uncertain"
* If **all** are "true" or "n/a" → overall_result = "true"
* "n/a" values should be treated as "true" for overall result calculation
* If something cannot be reliably determined from the image → mark it "uncertain"
* Do **not** guess. Be conservative.
* ONLY check the parameters listed above - do not check rules for other genders.

Return **ONLY** valid JSON in this exact format:

{{
  "overall_result": "true" | "false" | "uncertain",
  "gender_detected": "{gender_type.lower()}",
  "checks": {{
    {", ".join([f'"{key}": "true" | "false" | "uncertain" | "n/a"' for key in rules_dict.keys()])}
  }},
  "issues": ["list of parameters that are false or uncertain"]
}}

**IMPORTANT**: 
- Return ONLY the JSON object, no explanations or extra text
- Use consistent parameter names from the rules above
- ONLY evaluate the {len(rules_dict)} parameters listed for {gender_type}
- Do not check parameters from other gender categories
- Do not make assumptions - if you cannot see something clearly, mark it as "uncertain"
- For female hair: check ONLY the applicable rule (short OR long), mark the other as "n/a"
- "n/a" means not applicable and should not be included in issues list
"""
    return prompt

def encode_image_to_base64(image_file):
    """Encode uploaded image to base64."""
    return base64.b64encode(image_file.read()).decode('utf-8')

def analyze_image_with_openai(image_base64):
    """Send image to OpenAI GPT-4o-mini for analysis."""
    
    # First, detect gender
    gender_detection_prompt = """Analyze this image and determine the gender of the airline cabin crew member.
Respond with ONLY one word: "male", "female", or "uncertain" (if you cannot determine).
Do not include any other text or explanation."""
    
    try:
        gender_response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": gender_detection_prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=10
        )
        
        gender_detected = gender_response.choices[0].message.content.strip().lower()
        
        # Validate gender detection
        if gender_detected not in ["male", "female", "uncertain"]:
            gender_detected = "uncertain"
        
        # Select appropriate rules based on detected gender
        if gender_detected == "male":
            rules = MALE_RULES
            gender_type = "male"
        elif gender_detected == "female":
            rules = FEMALE_RULES
            gender_type = "female"
        else:
            # If uncertain, return without detailed analysis
            return {
                "overall_result": "uncertain",
                "gender_detected": "uncertain",
                "checks": {},
                "issues": ["gender_detection_failed"],
                "message": "Cannot determine gender to apply appropriate rules"
            }
        
        # Now analyze against the rules
        analysis_prompt = create_prompt(rules, gender_type)
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": analysis_prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=1000,
            temperature=0.1  # Low temperature for more consistent results
        )
        
        # Extract the JSON response
        result_text = response.choices[0].message.content.strip()
        
        # Remove markdown code blocks if present
        if result_text.startswith("```"):
            result_text = result_text.split("```")[1]
            if result_text.startswith("json"):
                result_text = result_text[4:]
            result_text = result_text.strip()
        
        # Parse JSON
        result = json.loads(result_text)
        
        # Post-process: Fix hair logic for females
        if gender_type == "female" and 'checks' in result:
            hair_short = result['checks'].get('hair_short_length')
            hair_long = result['checks'].get('hair_long_style')
            
            # If both are not "n/a", fix it - one must be n/a
            if hair_short != 'n/a' and hair_long != 'n/a':
                # If one is false and one is not, set the false one to n/a
                if hair_short == 'false' and hair_long in ['true', 'uncertain']:
                    result['checks']['hair_short_length'] = 'n/a'
                elif hair_long == 'false' and hair_short in ['true', 'uncertain']:
                    result['checks']['hair_long_style'] = 'n/a'
        
        # Post-process: Enforce decision logic
        if 'checks' in result:
            false_count = sum(1 for v in result['checks'].values() if v == 'false')
            uncertain_count = sum(1 for v in result['checks'].values() if v == 'uncertain')
            
            # Apply decision logic
            if false_count >= 3:
                result['overall_result'] = 'false'
            elif false_count >= 1 and false_count <= 2:
                result['overall_result'] = 'uncertain'
            elif uncertain_count > 0:
                result['overall_result'] = 'uncertain'
            else:
                # All are true or n/a
                result['overall_result'] = 'true'
            
            # Update issues list
            issues = []
            for key, value in result['checks'].items():
                if value in ['false', 'uncertain']:
                    issues.append(key)
            result['issues'] = issues
        
        return result
        
    except json.JSONDecodeError as e:
        print(f"JSON Parse Error: {str(e)}")
        if 'result_text' in locals():
            print(f"Raw response: {result_text}")
        return {
            "error": "Failed to parse OpenAI response as JSON",
            "details": str(e),
            "raw_response": result_text if 'result_text' in locals() else None
        }
    except Exception as e:
        print(f"OpenAI API Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "error": "OpenAI API error",
            "details": str(e),
            "type": type(e).__name__
        }

@app.route('/', methods=['GET'])
def index():
    """Serve the HTML interface."""
    return send_from_directory('static', 'index.html')

@app.route('/api', methods=['GET'])
def api_info():
    """API documentation endpoint."""
    return jsonify({
        "service": "Grooming Check API",
        "version": "1.0",
        "description": "AI-powered airline cabin crew uniform and grooming compliance checker",
        "endpoints": {
            "GET /": "Web interface",
            "GET /api": "API documentation",
            "GET /health": "Health check",
            "POST /analyze": "Analyze crew member image (multipart/form-data with 'image' field)",
            "GET /rules": "View all grooming rules"
        },
        "usage": {
            "example": "curl -X POST -F 'image=@photo.jpg' http://localhost:5001/analyze"
        }
    }), 200

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "message": "Grooming Check API is running"
    }), 200


@app.route('/analyze', methods=['POST'])
def analyze_uniform():
    """
    Analyze uploaded image for uniform and grooming compliance.
    
    Expects:
    - multipart/form-data with 'image' file field
    
    Returns:
    - JSON with compliance check results
    """
    
    # Check if image file is present
    if 'image' not in request.files:
        return jsonify({
            "error": "No image file provided",
            "message": "Please upload an image file with the key 'image'"
        }), 400
    
    image_file = request.files['image']
    
    # Check if file has a name
    if image_file.filename == '':
        return jsonify({
            "error": "Empty filename",
            "message": "Please select a valid image file"
        }), 400
    
    # Validate file type
    allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}
    file_ext = image_file.filename.rsplit('.', 1)[1].lower() if '.' in image_file.filename else ''
    
    if file_ext not in allowed_extensions:
        return jsonify({
            "error": "Invalid file type",
            "message": f"Allowed types: {', '.join(allowed_extensions)}"
        }), 400
    
    try:
        
        image_base64 = encode_image_to_base64(image_file)
        
        
        result = analyze_image_with_openai(image_base64)
        
        
        if "error" in result:
            return jsonify(result), 500
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({
            "error": "Processing error",
            "details": str(e)
        }), 500


if __name__ == '__main__':
    # Check if API key is set
    if not os.getenv('OPENAI_API_KEY'):
        print("Warning: OPENAI_API_KEY not found in environment variables.")
        print("Please create a .env file with your OpenAI API key.")
    
    port = int(os.getenv('PORT', 5001))
    app.run(debug=True, host='0.0.0.0', port=port)

