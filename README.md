# Airline Cabin Crew Grooming Check API

A Flask-based REST API that uses OpenAI's GPT-4o-mini model to analyze images of airline cabin crew members and validate their uniform and grooming compliance against predefined rules.

## Features

- **Image Analysis**: Upload cabin crew photos for automated compliance checking
- **Gender Detection**: Automatically detects gender and applies appropriate rules
- **Comprehensive Validation**: Checks multiple parameters including uniform, grooming, and accessories
- **Conservative Assessment**: Returns "uncertain" when elements cannot be reliably determined
- **JSON Response**: Clean, structured JSON output for easy integration

## Requirements

- Python 3.8+
- OpenAI API key with GPT-4o-mini access

## Installation

1. **Clone or navigate to the project directory**:
   ```powershell
   cd c:\py\groomcheck
   ```

2. **Create a virtual environment** (recommended):
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   - Copy `.env.example` to `.env`:
     ```powershell
     Copy-Item .env.example .env
     ```
   - Edit `.env` and add your OpenAI API key:
     ```
     OPENAI_API_KEY=sk-your-actual-api-key-here
     ```

## Usage

### Start the Server

```powershell
python app.py
```

The API will be available at `http://localhost:5000`

### API Endpoints

#### 1. Health Check
```
GET /health
```
Returns server status.

**Response**:
```json
{
  "status": "healthy",
  "service": "Grooming Check API"
}
```

#### 2. Analyze Image
```
POST /analyze
```
Upload an image for compliance analysis.

**Request**:
- Content-Type: `multipart/form-data`
- Body: `image` file field (PNG, JPG, JPEG, GIF, BMP, WEBP)

**Example using curl**:
```powershell
curl -X POST -F "image=@path\to\crew_photo.jpg" http://localhost:5000/analyze
```

**Example using Python**:
```python
import requests

url = "http://localhost:5000/analyze"
files = {"image": open("crew_photo.jpg", "rb")}
response = requests.post(url, files=files)
print(response.json())
```

**Response**:
```json
{
  "overall_result": "false",
  "gender_detected": "male",
  "checks": {
    "hair_length": "true",
    "beard": "true",
    "tie": "false",
    "epaulettes": "true",
    "jacket": "true",
    "vest": "true",
    "belt": "true",
    "trousers": "true",
    "shoes": "true"
  },
  "issues": ["tie"]
}
```

#### 3. Get Rules
```
GET /rules
```
Returns the complete set of grooming rules for both male and female crew members.

**Response**:
```json
{
  "male_rules": {
    "hair_length": "hair must not exceed 3 cm",
    "beard": "must be clean-shaven",
    ...
  },
  "female_rules": {
    "hair_short_length": "if hair is short, maximum length at neck level",
    ...
  }
}
```

## Validation Rules

### Male Cabin Crew
- **hair_length**: hair must not exceed 3 cm
- **beard**: must be clean-shaven
- **tie**: must be worn and properly aligned
- **epaulettes**: must be worn
- **jacket**: must be worn and ironed
- **vest**: must be present
- **belt**: must be present
- **trousers**: must be present and ironed
- **shoes**: must be clean and appropriate

### Female Cabin Crew
- **hair_short_length**: if hair is short, maximum length at neck level
- **hair_long_style**: if hair is long, must be styled as a ballerina bun
- **cap**: must be worn
- **makeup**: must be natural
- **false_eyelashes**: must NOT be present
- **scarf**: must be worn
- **epaulettes**: must be worn
- **jacket**: must be worn and ironed
- **dress**: must be present and ironed
- **belt**: must be present
- **skirt_length**: must be at knee level
- **shoes**: must be appropriate

## Decision Logic

The API uses the following logic to determine `overall_result`:

1. If **any** mandatory parameter is `"false"` → `overall_result = "false"`
2. If **none** are `"false"` but **at least one** is `"uncertain"` → `overall_result = "uncertain"`
3. If **all** are `"true"` → `overall_result = "true"`

The API is conservative: if something cannot be reliably determined from the image, it marks it as `"uncertain"` rather than guessing.

## Response Format

All analysis responses follow this structure:

```json
{
  "overall_result": "true" | "false" | "uncertain",
  "gender_detected": "male" | "female" | "uncertain",
  "checks": {
    "parameter_name": "true" | "false" | "uncertain",
    ...
  },
  "issues": ["list", "of", "problematic", "parameters"]
}
```

## Error Handling

The API returns appropriate HTTP status codes:

- `200 OK`: Successful analysis
- `400 Bad Request`: Invalid input (missing file, wrong format)
- `500 Internal Server Error`: Processing or API errors

Error responses include details:
```json
{
  "error": "Error type",
  "message": "Detailed error message"
}
```

## Testing

You can test the API using:

1. **curl** (PowerShell):
   ```powershell
   curl -X POST -F "image=@test_image.jpg" http://localhost:5000/analyze
   ```

2. **Postman**: 
   - Set method to POST
   - URL: `http://localhost:5000/analyze`
   - Body: form-data, key: `image`, type: File

3. **Python script**:
   ```python
   import requests
   
   response = requests.post(
       "http://localhost:5000/analyze",
       files={"image": open("test_image.jpg", "rb")}
   )
   print(response.json())
   ```

## Security Considerations

- Keep your `.env` file secure and never commit it to version control
- The `.gitignore` file is configured to exclude sensitive files
- Consider implementing authentication for production use
- Validate and sanitize all file uploads
- Set appropriate file size limits

## Troubleshooting

**Issue**: `OPENAI_API_KEY not found`
- **Solution**: Ensure `.env` file exists and contains a valid OpenAI API key

**Issue**: `Invalid file type`
- **Solution**: Only upload PNG, JPG, JPEG, GIF, BMP, or WEBP files

**Issue**: API returns `uncertain` for many fields
- **Solution**: Ensure the uploaded image is clear, well-lit, and shows the full uniform

## License

This project is provided as-is for uniform compliance checking purposes.

## API Costs

This API uses OpenAI's GPT-4o-mini model. Each image analysis makes 2 API calls:
1. Gender detection (minimal tokens)
2. Full compliance check (~1000 max tokens)

Monitor your OpenAI usage to manage costs.
