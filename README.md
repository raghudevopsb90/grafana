# Roboshop Grafana dashboards

Dashboard JSON for the Roboshop EKS namespace.

## Roboshop / Namespace Overview

File: `dashboards/roboshop-overview.json`

Shows every pod and workload in `roboshop` (or another namespace from the dropdown):

- Health stats: ready vs not ready, waiting/crash, restarts, unavailable replicas
- Anomaly table for pods that are not ready, waiting, restarting, or recently failed
- Full pod inventory with CPU, memory, and memory vs limit
- Workload replica health for Deployments and StatefulSets
- Service map of the standard Roboshop apps and datastores
- CPU, memory, network, restart, and readiness timelines

Red and orange cells are anomalies. **Not deployed** on the service map means that standard Roboshop service is not in the namespace yet.

Regenerate the JSON after editing the builder:

```bash
python3 dashboards/build_roboshop_overview.py
```

## Deploy

```bash
./deploy-dashboard.sh
```

The script uses `kubectl` to read the Grafana LoadBalancer hostname and admin password from the `monitoring` namespace, then imports the dashboard. Run it from a machine that can talk to the cluster.
