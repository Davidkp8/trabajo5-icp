#!/bin/bash
# Elimina todos los recursos del trabajo
export AWS_DEFAULT_REGION=us-east-1
STACK=dafit-batch-stack-$ID

aws s3 rm s3://alucloud$ID-dafit-batch --recursive

# El usuario no tiene lambda:GetEventSourceMapping, así que CloudFormation no puede borrar
# el disparador SQS -> Lambda. Se borra antes con la CLI y se excluye del borrado de la pila.
for uuid in $(aws lambda list-event-source-mappings --function-name lambda-dafit-batch-$ID \
              --query 'EventSourceMappings[].UUID' --output text); do
  aws lambda delete-event-source-mapping --uuid $uuid
done

aws cloudformation delete-stack --stack-name $STACK
if ! aws cloudformation wait stack-delete-complete --stack-name $STACK; then
  aws cloudformation delete-stack --stack-name $STACK --retain-resources QueueTrigger
  aws cloudformation wait stack-delete-complete --stack-name $STACK
fi

aws s3 rb s3://alucloud$ID-dafit-code --force
aws logs delete-log-group --log-group-name /aws/lambda/lambda-dafit-batch-$ID
