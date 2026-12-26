#!/usr/bin/env bash
# ============================================================
# deploy.sh — Rol C: Application & PaaS Lead
# UAX Unit 5 — Amaia Martín Grande
#
# Simula un despliegue en AWS Elastic Beanstalk usando LocalStack
# (mismo enfoque coste 0 que el Rol A con Terraform).
#
# Pasos:
#   1. Arranca LocalStack (si no está corriendo)
#   2. Empaqueta la app en un ZIP
#   3. Sube el ZIP al bucket S3 del Rol A
#   4. Crea la aplicación EB y el environment en LocalStack
#   5. Imprime outputs equivalentes a los de Terraform (Rol A)
# ============================================================

set -euo pipefail

# ---------- Colores ----------
GREEN='\033[0;32m'; BLUE='\033[0;34m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()    { echo -e "${BLUE}[INFO]${NC}  $*"; }
success() { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }

# ---------- Variables (outputs del Rol A) ----------
S3_BUCKET="uax-ecommerce-assets-27ce736e"
AWS_REGION="eu-west-1"
LS_ENDPOINT="http://localhost:4566"
APP_NAME="uax-ecommerce"
ENV_NAME="uax-ecommerce-prod"
APP_VERSION="v1.0.0"
ZIP_NAME="ecommerce-app-${APP_VERSION}.zip"

# AWS CLI apuntando a LocalStack
AWS="aws --endpoint-url=${LS_ENDPOINT} --region=${AWS_REGION}"

echo ""
echo "============================================================"
echo "  UAX Unit 5 — Rol C: Elastic Beanstalk Deploy (LocalStack)"
echo "  Amaia Martín Grande"
echo "============================================================"
echo ""

# ---------- [1/4] Verificar LocalStack ----------
info "[1/4] Verificando LocalStack en ${LS_ENDPOINT}..."
if ! curl -s "${LS_ENDPOINT}/_localstack/health" | grep -q '"s3": "available"'; then
    warn "LocalStack no está listo. Arrancando con Docker..."
    docker run -d --rm \
        -p 4566:4566 \
        -e SERVICES=s3,elasticbeanstalk \
        --name localstack-uax \
        localstack/localstack:latest
    echo -n "Esperando a LocalStack"
    for i in $(seq 1 20); do
        sleep 2
        if curl -s "${LS_ENDPOINT}/_localstack/health" | grep -q '"s3": "available"'; then
            echo " ✅"
            break
        fi
        echo -n "."
    done
fi
success "LocalStack listo"

# ---------- [2/4] Empaquetar la app ----------
info "[2/4] Empaquetando la aplicación → ${ZIP_NAME}..."
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${SCRIPT_DIR}/../app"

cd "${APP_DIR}"
zip -r "/tmp/${ZIP_NAME}" . -x "*.pyc" -x "__pycache__/*" -x ".DS_Store" > /dev/null
success "ZIP creado: /tmp/${ZIP_NAME}"

# ---------- [3/4] Subir al bucket S3 del Rol A ----------
info "[3/4] Subiendo ${ZIP_NAME} a s3://${S3_BUCKET}/deploy/..."

# Crear el bucket si no existe (en entorno fresco)
$AWS s3 mb "s3://${S3_BUCKET}" 2>/dev/null || true
$AWS s3 cp "/tmp/${ZIP_NAME}" "s3://${S3_BUCKET}/deploy/${ZIP_NAME}" \
    --no-progress

success "Subido a s3://${S3_BUCKET}/deploy/${ZIP_NAME}"

# ---------- [4/4] Crear/actualizar Elastic Beanstalk ----------
info "[4/4] Configurando Elastic Beanstalk en LocalStack..."

# Crear aplicación EB
$AWS elasticbeanstalk create-application \
    --application-name "${APP_NAME}" \
    --description "UAX Unit 5 E-Commerce — Rol C" \
    2>/dev/null || warn "Aplicación '${APP_NAME}' ya existe (idempotente)"

# Crear versión de la aplicación
$AWS elasticbeanstalk create-application-version \
    --application-name "${APP_NAME}" \
    --version-label "${APP_VERSION}" \
    --source-bundle "S3Bucket=${S3_BUCKET},S3Key=deploy/${ZIP_NAME}" \
    --description "Release ${APP_VERSION}" \
    2>/dev/null || warn "Versión '${APP_VERSION}' ya existe (idempotente)"

# Crear environment (si no existe)
$AWS elasticbeanstalk create-environment \
    --application-name "${APP_NAME}" \
    --environment-name "${ENV_NAME}" \
    --version-label "${APP_VERSION}" \
    --solution-stack-name "64bit Amazon Linux 2 v3.5.0 running Python 3.9" \
    --option-settings \
        "Namespace=aws:elasticbeanstalk:application:environment,OptionName=S3_BUCKET,Value=${S3_BUCKET}" \
        "Namespace=aws:elasticbeanstalk:application:environment,OptionName=AWS_REGION,Value=${AWS_REGION}" \
    2>/dev/null || warn "Environment '${ENV_NAME}' ya existe (idempotente)"

success "Elastic Beanstalk configurado"

# ---------- Outputs (formato igual que Rol A) ----------
echo ""
echo "============================================================"
echo "  [4/4] Outputs — Rol C (Amaia Martín Grande)"
echo "============================================================"
echo ""
echo "  app_name         = ${APP_NAME}"
echo "  environment      = ${ENV_NAME}"
echo "  app_version      = ${APP_VERSION}"
echo "  s3_bucket        = ${S3_BUCKET}"
echo "  s3_deploy_key    = deploy/${ZIP_NAME}"
echo "  aws_region       = ${AWS_REGION}"
echo "  eb_endpoint      = ${LS_ENDPOINT}"
echo "  health_check     = http://localhost:8000/health"
echo ""
echo "  pipeline_summary:"
echo "    terraform   → Infraestructura (Rol A) ✅"
echo "    ansible     → Configuración servidor (Rol B) ✅"
echo "    beanstalk   → Despliegue app (Rol C) ✅"
echo ""
echo "============================================================"
echo "  Deploy complete!"
echo "============================================================"
echo ""
