# Estado de los trabajos (DynamoDB) y de las colas (SQS)
# Uso: python3 status.py [--watch] | python3 status.py <job_id>
import json
import os
import sys
import time
from collections import Counter

import boto3

ID = os.environ['ID']
table = boto3.resource('dynamodb', region_name='us-east-1').Table(f'alucloud{ID}-dafit-jobs')
sqs = boto3.client('sqs', region_name='us-east-1')
s3 = boto3.client('s3', region_name='us-east-1')


def summary():
    items = sorted(table.scan()['Items'], key=lambda i: int(i.get('created_at', 0)))
    print(f"{'job_id':14} {'tipo':8} {'estado':8} {'int.':>4} {'seg.':>6} {'frío':>5}  error")
    for i in items:
        dur = f"{int(i['duration_ms']) / 1000:.1f}" if 'duration_ms' in i else ''
        print(f"{i['job_id']:14} {i.get('plan_type', ''):8} {i['status']:8} {int(i.get('attempts', 0)):>4} "
              f"{dur:>6} {'sí' if i.get('cold_start') else '':>5}  {i.get('error', '')[:50]}")
    print('\n' + ', '.join(f'{k}: {v}' for k, v in Counter(i['status'] for i in items).items()))
    done = [int(i['duration_ms']) / 1000 for i in items if i['status'] == 'done']
    if done:
        print(f'duración: media {sum(done) / len(done):.1f} s, máx. {max(done):.1f} s')
    for name, queue in [('cola', f'sqs-alucloud{ID}-dafit'), ('dlq', f'sqs-alucloud{ID}-dafit-dlq')]:
        url = sqs.get_queue_url(QueueName=queue)['QueueUrl']
        a = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=['All'])['Attributes']
        print(f"{name}: {a['ApproximateNumberOfMessages']} pendientes / "
              f"{a['ApproximateNumberOfMessagesNotVisible']} en proceso")


if len(sys.argv) > 1 and sys.argv[1] != '--watch':
    item = table.get_item(Key={'job_id': sys.argv[1]})['Item']
    print(json.dumps(item, indent=2, ensure_ascii=False, default=str))
    if 'result_key' in item:
        body = s3.get_object(Bucket=f'alucloud{ID}-dafit-batch', Key=item['result_key'])['Body'].read()
        print(json.dumps(json.loads(body), indent=2, ensure_ascii=False))
elif '--watch' in sys.argv:
    while True:
        os.system('clear')
        summary()
        time.sleep(5)
else:
    summary()
