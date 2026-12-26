**English** · [Español](README.md)

<p align="center"><img src="assets/header.svg" alt="Requests flowing into Elasticsearch and InfluxDB" width="100%"></p>

# E-commerce DevOps: monitoring and deployment

A test shop that records everything that happens, and a simulated AWS deployment. Team project for DevOps (UAX), where each person had a role.

**Author:** Amaia Martín Grande

**[Open the live demo](https://amg00005.github.io/ecommerce-devops-monitoring/)**

[![Demo preview](assets/demo.png)](https://amg00005.github.io/ecommerce-devops-monitoring/)

The demo is the shop page in Spanish, with no server behind it.

## Monitoring (`monitoring/`)

The app produces logs and metrics, and Fluent Bit collects and routes them:

- **Logs:** Elasticsearch and Kibana.
- **Metrics:** InfluxDB and Grafana, with alerts for latency and failed payments.

### Load tests with Locust

| Users | Requests | Per second | Median | 95th percentile |
|---|---|---|---|---|
| 10 | 1,389 | 23.5 | 20 ms | 460 ms |
| 50 | 6,733 | 113.8 | 18 ms | 500 ms |
| 200 | 24,293 | 409.9 | 22 ms | 550 ms |
| 500 | 100,005 | 834.6 | 110 ms | 990 ms |

About 14% of requests fail, most of them on purpose: the test asks for products that do not exist and impossible quantities to check that the alerts work.

```bash
cd monitoring
cp .env.example .env
bash start.sh
```

`start.sh` waits for everything to start and sets up the dashboards. Grafana uses `admin` / `admin`: do not expose it to the internet.

## Deployment (`deploy/`)

My part, role C: a Flask app packaged for Elastic Beanstalk and a script that deploys it to LocalStack, a free AWS simulator. The team handled infrastructure with Terraform (role A) and configuration with Ansible (role B), which are not in this repo.

```bash
cd deploy
bash scripts/deploy.sh
cd app && pip install -r requirements.txt && python app.py
```
