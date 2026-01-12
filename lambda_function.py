import json
import boto3
import os
import math
import tempfile
import base64

# S3 Client
s3 = boto3.client(
    's3',
    region_name='us-east-1'
)

BUCKET_NAME = os.environ.get('BUCKET_NAME', 'canatex-files')

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Allow-Methods": "GET,DELETE,OPTIONS"
}

def get_s3_files(event):
    try:
        query_params = event.get("queryStringParameters")
        page = int(query_params.get("page", 1))
        limit = int(query_params.get("limit", 10))
        sort_by = query_params.get("sortBy", "lastModified")  # name, size, lastModified
        sort_order = query_params.get("sortOrder", "desc")
        search = query_params.get("search", "").lower() 

        response = s3.list_objects_v2(Bucket=BUCKET_NAME)
        contents = response.get('Contents', [])

        if not contents:
            return {
                'statusCode': 200,
                'body': json.dumps({'success': True, 'files': [], 'total': 0, 'totalPages': 0})
            }

        # Sorting
        reverse = sort_order == "desc"
        # if sort_by == "name":
        #     files = sorted(contents, key=lambda x: x['Key'].lower(), reverse=reverse)
        # elif sort_by == "size":
        #     files = sorted(contents, key=lambda x: x['Size'], reverse=reverse)
        # else:  # default lastModified
        #     files = sorted(contents, key=lambda x: x['LastModified'], reverse=reverse)

        # --- Free text search ---
        if search:
            contents = [item for item in contents if search in item['Key'].lower()]

        # --- Sorting ---
        reverse = sort_order == "desc"
        if sort_by == "name":
            files = sorted(contents, key=lambda x: x['Key'].lower(), reverse=reverse)
        elif sort_by == "size":
            files = sorted(contents, key=lambda x: x['Size'], reverse=reverse)
        else:  # default lastModified
            files = sorted(contents, key=lambda x: x['LastModified'], reverse=reverse)

        #files = sorted(contents, key=lambda x: x['LastModified'], reverse=True)

        files = [
            {
                'key': item['Key'],
                'lastModified': item['LastModified'].isoformat(),
                'size': item['Size']
            }
            for item in files
        ]

        total_files = len(files)
        total_pages = math.ceil(total_files / limit)

        start = (page - 1) * limit
        end = start + limit
        paginated_files = files[start:end]

        return {
            "statusCode": 200,
            "headers": CORS_HEADERS,
            "body": json.dumps({
                "success": True,
                "files": paginated_files,
                "total": total_files,
                "totalPages": total_pages,
                "currentPage": page,
                "limit": limit
        })
}

    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'success': False, 'error': str(e)})
        }

def download_file(event):
    try:
        query_params = event.get("queryStringParameters") or {}
        key = query_params.get("key")

        # Ensure key is a string
        if isinstance(key, list):
            key = key[0]
        if not key or not isinstance(key, str):
            return {
                "statusCode": 400,
                "headers": CORS_HEADERS,
                "body": json.dumps({"success": False, "error": "Missing or invalid file key"})
            }

        with tempfile.NamedTemporaryFile(delete=False) as tmp_file:
            s3.download_fileobj(BUCKET_NAME, key, tmp_file)
            tmp_file_path = tmp_file.name

        with open(tmp_file_path, "rb") as f:
            file_data = f.read()

        return {
            "statusCode": 200,
            "headers": {
                **CORS_HEADERS,
                "Content-Type": "application/octet-stream",
                "Content-Disposition": f'attachment; filename="{os.path.basename(key)}"'
            },
            "isBase64Encoded": True,
            "body": base64.b64encode(file_data).decode("utf-8")
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'success': False, 'error': str(e)})
        }

def generate_presigned_url(event):
    try:
        body = event.get("body")
        if not body:
            return {
                "statusCode": 400,
                "headers": CORS_HEADERS,
                "body": json.dumps({"success": False, "error": "Missing request body"})
            }

        # Decode if body is base64
        if event.get("isBase64Encoded"):
            body = base64.b64decode(body).decode("utf-8")

        data = json.loads(body)

        file_name = data.get("fileName")
        content_type = data.get("contentType", "application/octet-stream")

        if not file_name:
            return {
                "statusCode": 400,
                "headers": CORS_HEADERS,
                "body": json.dumps({"success": False, "error": "fileName is required"})
            }

        # Generate a presigned URL valid for 10 minutes
        url = s3.generate_presigned_url(
            "put_object",
            Params={"Bucket": BUCKET_NAME, "Key": file_name, "ContentType": content_type},
            ExpiresIn=600
        )

        return {
            "statusCode": 200,
            "headers": CORS_HEADERS,
            "body": json.dumps({
                "success": True,
                "uploadUrl": url,
                "fileKey": file_name
            })
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "headers": CORS_HEADERS,
            "body": json.dumps({"success": False, "error": str(e)})
        }
    
def delete_file(event):
    try:
        query_params = event.get("queryStringParameters") or {}
        key = query_params.get("key")

        # Ensure key is valid
        if not key or not isinstance(key, str):
            return {
                "statusCode": 400,
                "headers": CORS_HEADERS,
                "body": json.dumps({"success": False, "error": "Missing or invalid file key"})
            }

        # Delete object from S3
        s3.delete_object(Bucket=BUCKET_NAME, Key=key)

        return {
            "statusCode": 200,
            "headers": CORS_HEADERS,
            "body": json.dumps({"success": True, "message": f"File '{key}' deleted successfully"})
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "headers": CORS_HEADERS,
            "body": json.dumps({"success": False, "error": str(e)})
        }



def lambda_handler(event, context):
    raw_path = event.get("rawPath", "")

    if raw_path.endswith("/s3-files"):
        return get_s3_files(event)
    elif raw_path.endswith("/download-file"):
        return download_file(event)
    elif raw_path.endswith("/upload-url"):
        return generate_presigned_url(event)
    elif raw_path.endswith("/delete-file"):
        return delete_file(event)
    else:
        return {
            'statusCode': 404,
            'body': json.dumps({'error': 'Not Found'})
        }