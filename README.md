[English](README.en.md) · **Español**

<p align="center"><img src="assets/cabecera.svg" alt="Peticiones que viajan a Elasticsearch e InfluxDB" width="100%"></p>

# E-commerce DevOps: monitorización y despliegue

Una tienda de prueba que registra todo lo que pasa y un despliegue simulado en AWS. Proyecto en equipo de DevOps (UAX), en el que cada persona tenía un rol.

**Autora:** Amaia Martín Grande

**[Abrir la demo en el navegador](https://amg00005.github.io/ecommerce-devops-monitoring/)**

[![Vista previa de la demo](assets/demo.png)](https://amg00005.github.io/ecommerce-devops-monitoring/)

La demo es la página de la tienda, sin servidor.

## Monitorización (`monitoring/`)

La aplicación genera logs y métricas, Fluent Bit los recoge y los reparte:

- **Logs:** Elasticsearch y Kibana.
- **Métricas:** InfluxDB y Grafana, con alertas de latencia y de pagos fallidos.

### Pruebas de carga con Locust

| Usuarios | Peticiones | Por segundo | Mediana | Percentil 95 |
|---|---|---|---|---|
| 10 | 1.389 | 23,5 | 20 ms | 460 ms |
| 50 | 6.733 | 113,8 | 18 ms | 500 ms |
| 200 | 24.293 | 409,9 | 22 ms | 550 ms |
| 500 | 100.005 | 834,6 | 110 ms | 990 ms |

Alrededor del 14 % de las peticiones da error, y la mayoría a propósito: la prueba pide productos que no existen y cantidades imposibles para comprobar que las alertas funcionan.

```bash
cd monitoring
cp .env.example .env
bash start.sh
```

`start.sh` espera a que todo arranque y configura los paneles. Grafana usa `admin` / `admin`: no lo expongas a internet.

## Despliegue (`deploy/`)

Mi parte, el rol C: una app en Flask empaquetada para Elastic Beanstalk y un script que la despliega en LocalStack, un simulador gratuito de AWS. El equipo se encargó de la infraestructura con Terraform (rol A) y de la configuración con Ansible (rol B), que no están en este repo.

```bash
cd deploy
bash scripts/deploy.sh
cd app && pip install -r requirements.txt && python app.py
```
