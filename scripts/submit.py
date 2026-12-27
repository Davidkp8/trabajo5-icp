# Encola trabajos subiendo PDFs a S3
# Uso: python3 submit.py <diet|workout> <fichero.pdf> [--copies N]
import argparse
import os
import uuid

import boto3

parser = argparse.ArgumentParser()
parser.add_argument('plan_type', choices=['diet', 'workout'])
parser.add_argument('file')
parser.add_argument('--copies', type=int, default=1)
args = parser.parse_args()

bucket = f"alucloud{os.environ['ID']}-dafit-batch"
s3 = boto3.client('s3', region_name='us-east-1')
data = open(args.file, 'rb').read()
name = os.path.basename(args.file)

for _ in range(args.copies):
    job_id = uuid.uuid4().hex[:12]
    s3.put_object(Bucket=bucket, Key=f'incoming/{args.plan_type}/{job_id}__{name}', Body=data)
    print(job_id)
