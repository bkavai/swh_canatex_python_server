# canatex-python-backend
Python based backend for Canatex web console and Canatex e:HCS iOS app.
This runs as a serverless AWS Lambda service. The service has the following apis,
- `/s3-files`, to fetch the files stored in S3 bucket with search, sort and pagination.
- `/download-file`, to download a file by providing the file name
- `/upload-url`, to create a pre-signed upload url, using which the frontend app can upload the file directly to AWS S3.
- `/delete-file`, to delete a file by providing the file name
