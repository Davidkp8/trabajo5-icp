# Trabajo 5 ICP

Trabajo de Infraestructuras de Cloud Público (máster MUCNAP, UPV). Es un back-end batch en AWS: subes un PDF con una dieta o una rutina a S3, se encola en SQS y una Lambda lo procesa con Gemini. El resultado se guarda en S3 y el estado de cada trabajo en DynamoDB. Si un trabajo falla tres veces, acaba en una DLQ y salta una alarma.

La Lambda usa el backend de DaFit, una app mía que es privada, así que ese código no está aquí y sin él no se puede construir el zip.

## Uso

Está pensado para la máquina de prácticas del curso, donde `ID` es el número de alumno.

```bash
DAFIT_DIR=/ruta/a/DaFit bash scripts/build.sh
bash scripts/deploy.sh
python3 scripts/submit.py workout plan.pdf --copies 20
python3 scripts/status.py --watch
bash scripts/destroy.sh
```

Por defecto la IA va simulada (espera entre 20 y 60 s). Para usar Gemini de verdad:

```bash
MOCK_AI=0 GEMINI_API_KEY=... bash scripts/deploy.sh
```

Con `MAX_CONCURRENCY` se cambia cuántas Lambdas trabajan a la vez (2 por defecto).
