# Worker Lambda: SQS -> importación del PDF con IA -> resultado en S3 y estado en DynamoDB.
import asyncio
import json
import logging
import os
import random
import secrets
import shutil
import tempfile
import time
import urllib.parse
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

# En Lambda solo se puede escribir en /tmp
TMP = Path(tempfile.gettempdir())
DB = TMP / 'catalog.db'
if not DB.exists():
    shutil.copyfile(Path(__file__).parent / 'catalog.db', DB)
os.environ.setdefault('SQLALCHEMY_DATABASE_URL', f'sqlite:///{DB.as_posix()}')
os.environ.setdefault('REVIEW_UPLOAD_DIR', str(TMP / 'uploads'))
os.environ.setdefault('JWT_SECRET_KEY', secrets.token_urlsafe(32))

from fastapi import HTTPException  # noqa: E402
from backend.db.session import SessionLocal  # noqa: E402
from backend.models import user, workout, nutrition, appointment, review, platform, billing, template  # noqa: E402,F401
from backend.services import ai_import  # noqa: E402

logger = logging.getLogger()
logger.setLevel(logging.INFO)

MAX_RECEIVE_COUNT = int(os.getenv('MAX_RECEIVE_COUNT', '3'))
TTL = 24 * 3600
s3 = boto3.client('s3')
table = boto3.resource('dynamodb').Table(os.getenv('JOBS_TABLE', ''))
cold = True

# Modo simulado: sustituye la llamada a Gemini por una espera para las pruebas de carga
if os.getenv('MOCK_AI') == '1':
    MOCK = {
        'diet': {'name': 'Dieta simulada', 'meals': [{'meal_name': 'Desayuno', 'options': [{'title': 'Opción 1', 'items': [
            {'name': 'Copos de avena', 'grams': 60, 'quantity': '60 g', 'calories': 225, 'protein': 8, 'carbs': 36, 'fats': 4}]}]}]},
        'workout': {'name': 'Rutina simulada', 'days': [{'day_name': 'Día 1', 'exercises': [
            {'exercise_name': 'Press de banca con barra', 'sets': 4, 'reps': '8-10'}]}]},
    }

    async def fake_gemini(parts, schema):
        await asyncio.sleep(random.uniform(float(os.getenv('MOCK_MIN_S', '20')), float(os.getenv('MOCK_MAX_S', '60'))))
        return json.loads(json.dumps(MOCK['diet' if schema is ai_import.AI_DIET_SCHEMA else 'workout']))

    ai_import.call_gemini = fake_gemini
    os.environ.setdefault('GEMINI_API_KEY', 'mock')


def process(content, filename, plan_type, instructions=''):
    if 'fail' in filename:  # fallo forzado para probar los reintentos y la DLQ
        raise RuntimeError('fallo de prueba')
    with SessionLocal() as db:
        return asyncio.run(ai_import.generate(db, 0, plan_type, instructions, content, filename))


def update(job_id, **fields):
    table.update_item(
        Key={'job_id': job_id},
        UpdateExpression='SET ' + ', '.join(f'#{k} = :{k}' for k in fields),
        ExpressionAttributeNames={f'#{k}': k for k in fields},
        ExpressionAttributeValues={f':{k}': v for k, v in fields.items()})


def start(job_id, plan_type, filename, is_cold):
    # Escritura condicional: si el trabajo ya terminó (mensaje duplicado) no se repite
    now = int(time.time())
    try:
        table.update_item(
            Key={'job_id': job_id},
            UpdateExpression='SET #s = :running, plan_type = :pt, filename = :fn, cold_start = :cold, '
                             'expires_at = :exp, created_at = if_not_exists(created_at, :now) ADD attempts :one',
            ConditionExpression='attribute_not_exists(#s) OR NOT #s IN (:done, :failed)',
            ExpressionAttributeNames={'#s': 'status'},
            ExpressionAttributeValues={':running': 'running', ':pt': plan_type, ':fn': filename, ':cold': is_cold,
                                       ':exp': now + TTL, ':now': now, ':one': 1, ':done': 'done', ':failed': 'failed'})
        return True
    except ClientError as e:
        if e.response['Error']['Code'] == 'ConditionalCheckFailedException':
            return False
        raise


def handle(bucket, key, receive_count, is_cold):
    # Clave: incoming/<diet|workout>/<job_id>__<nombre>
    _, plan_type, name = key.split('/')
    job_id, _, filename = name.partition('__')
    if not start(job_id, plan_type, filename, is_cold):
        return
    t0 = time.monotonic()
    obj = s3.get_object(Bucket=bucket, Key=key)
    instructions = urllib.parse.unquote(obj['Metadata'].get('instructions', ''))
    try:
        result = process(obj['Body'].read(), filename, plan_type, instructions)
    except HTTPException as e:  # error esperado: no se reintenta
        update(job_id, status='failed', error=str(e.detail), duration_ms=int((time.monotonic() - t0) * 1000))
        return
    except Exception as e:  # error inesperado: vuelve a la cola y tras 3 intentos va a la DLQ
        last = receive_count >= MAX_RECEIVE_COUNT
        update(job_id, status='failed' if last else 'queued', error=repr(e)[:300])
        raise
    s3.put_object(Bucket=bucket, Key=f'results/{job_id}.json', ContentType='application/json',
                  Body=json.dumps(result, ensure_ascii=False).encode())
    ms = int((time.monotonic() - t0) * 1000)
    update(job_id, status='done', result_key=f'results/{job_id}.json', duration_ms=ms, finished_at=int(time.time()))
    logger.info(json.dumps({'event': 'done', 'job_id': job_id, 'duration_ms': ms, 'cold_start': is_cold}))


def lambda_handler(event, context):
    global cold
    is_cold, cold = cold, False
    failures = []
    for msg in event['Records']:
        try:
            body = json.loads(msg['body'])
            receive_count = int(msg['attributes']['ApproximateReceiveCount'])
            for rec in body.get('Records', []):  # el evento de prueba de S3 no trae Records
                key = urllib.parse.unquote_plus(rec['s3']['object']['key'])
                handle(rec['s3']['bucket']['name'], key, receive_count, is_cold)
        except Exception:
            logger.exception('Error en el mensaje %s', msg['messageId'])
            failures.append({'itemIdentifier': msg['messageId']})
    return {'batchItemFailures': failures}
