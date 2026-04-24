# TezEmojiBot Monitoring Module Hardening Plan

## Summary
Tanlangan yo‘nalish: `risk-first`. Avval monitoring drift va operatsion ishonchlilik yopiladi, keyin observability’ni boyitadigan metrics va dashboard workstream’lari qo‘shiladi. Maqsad: `Prometheus + Grafana + alerts + docs` bir-biriga mos, restartga chidamli, CI bilan himoyalangan, va production troubleshooting uchun tayyor holatga kelishi.

## Key Changes
### 1. Monitoring config’larni to‘liq provisioning-driven qilish
- Grafana uchun yagona source-of-truth repo ichidagi provisioning va dashboard asset bo‘ladi; live manual import’lar qo‘llanmaydi.
- Prometheus config, alerts, Grafana datasource, dashboard provider va dashboard asset deployment stack’da faqat file mount orqali yuklanadi.
- Dashboard UID, datasource UID, Prometheus job naming va metric query naming bir contract sifatida lock qilinadi.
- Implementatsiya markazi:
  - `monitoring/prometheus`
  - `monitoring/grafana`
  - deployment compose/start script layer

### 2. Prometheus validation’ni CI ga qo‘shish
- CI workflow’da `promtool check config` va `promtool check rules` step’lari majburiy qilinadi.
- Validation input sifatida repo’dagi `prometheus.yml` va `alerts.yml` ishlatiladi.
- Failure bo‘lsa pipeline red bo‘ladi; monitoring config drift endi faqat runtime’da bilinmaydi.

### 3. Grafana smoke-check qo‘shish
- CI yoki deploy verification’da quyilar tekshiriladi:
  - datasource UID resolve bo‘lishi
  - dashboard UID mavjud bo‘lishi
  - dashboard panel soni va asosiy panel title’lari kutilgan shape’da bo‘lishi
- Runtime smoke-check:
  - `/api/health`
  - `/api/datasources`
  - `/api/dashboards/uid/<uid>`
- Maqsad: “Grafana turibdi, lekin eski/manual dashboard ko‘rsatyapti” regressiyasini bloklash.

### 4. Metric contract’ni yagona source-of-truth qilish
- Observability docs va dashboard query’lari amaldagi metric names bilan 1:1 moslanadi.
- `job` naming final standard sifatida lock qilinadi:
  - `tezemojibot`
  - `tezemojibot_worker`
- Metric inventory dokumenti qo‘shiladi: har metric uchun producer, labels, consumer dashboard/alert, va expectation.
- `docs/OBSERVABILITY_RUNBOOK.md` real runtime’dagi contract’ga mos ravishda qayta qisqartiriladi va normativ hujjatga aylantiriladi.

### 5. Missing operational metrics’ni to‘liq implement qilish
- Worker metrics real ravishda dashboard va alertlarga yetadigan darajaga chiqariladi:
  - `tezemojibot_tasks_total{task_type,status}`
  - `tezemojibot_task_duration_seconds`
  - `tezemojibot_cache_ops_total{layer,result}`
  - `tezemojibot_handler_errors_total{handler,error_type}`
- Metric producer’lar bot/worker path’da audit qilinadi; hozir faqat kodda bor, lekin scrape’da chiqmayotgan joylar instrumentatsiya gap sifatida yopiladi.
- Dashboard’da metric yo‘qligi sababli workaround qilingan panel’lar keyin yana “real business signal” panellarga qaytariladi.

### 6. Alert rules’ni severity + ownership + runbook bilan boyitish
- Har alert’da quyilar standart bo‘ladi:
  - `severity`
  - `service`
  - `owner`
  - `runbook_url`
- Annotation’lar operatsion formatga o‘tkaziladi:
  - `summary`
  - `description`
  - `impact`
  - `action`
- Alert expression’lar final job names bilan moslanadi; eski `tezemojibot-bot` / `tezemojibot-worker` naming tozalanadi.

### 7. App va infra dashboard’larni ajratish
- Hozirgi `TezEmojiBot` dashboard app-level observability uchun qoladi.
- Yangi alohida infra dashboard qo‘shiladi:
  - node exporter
  - cadvisor/docker
  - redis exporter
  - postgres exporter
- Natija: app incident va host/container incident troubleshooting bir-biridan ajraladi.

### 8. Prometheus retention va storage policy’ni lock qilish
- Prometheus launch config’da retention final qilinadi:
  - default: `--storage.tsdb.retention.time=15d`
- Disk usage monitoring threshold’lari alohida alert yoki runbook qoidasi bilan beriladi.
- Retention repo va deployment compose/start script’da bir xil bo‘ladi; hidden deployment va repo o‘rtasidagi drift yopiladi.

### 9. Monitoring runbook yozish
- Yangi operatsion hujjat qo‘shiladi:
  - `docs/MONITORING_RUNBOOK.md`
- Unda kamida quyilar bo‘ladi:
  - Prometheus target `DOWN`
  - Grafana datasource broken
  - dashboard empty
  - alert firing triage
  - Jaeger trace kelmayapti
  - retention/disk issue
- Har scenariy uchun `check -> likely cause -> fix -> verify` format ishlatiladi.

## Public Interfaces / Contracts
- Final Prometheus job names:
  - `tezemojibot`
  - `tezemojibot_worker`
- Final Grafana datasource UID:
  - `tezemojibot-prometheus`
- New documentation contract:
  - metric inventory
  - runbook URL references inside alert annotations
- New CI contract:
  - Prometheus config/rule validation required
  - Grafana dashboard smoke validation required
- New runtime/storage contract:
  - Prometheus retention explicit flag bilan boshqariladi

## Test Plan
- Static checks:
  - `promtool check config monitoring/prometheus/prometheus.yml`
  - `promtool check rules monitoring/prometheus/alerts.yml`
  - Grafana dashboard JSON schema/parse validation
  - provisioning YAML parse validation
- CI smoke checks:
  - datasource UID exists
  - dashboard UID exists
  - expected panel titles present
- Runtime verification:
  - `up{job="tezemojibot"} == 1`
  - `up{job="tezemojibot_worker"} == 1`
  - Grafana restartdan keyin dashboard `provisioned=true`
  - datasource `readOnly=true`
- Metrics acceptance:
  - worker task ishlatilganda `tezemojibot_tasks_total` va `tezemojibot_task_duration_seconds` real sample beradi
  - cache hit/miss flow’da `tezemojibot_cache_ops_total` sample beradi
  - handler exception’da `tezemojibot_handler_errors_total` sample beradi
- Alert acceptance:
  - readiness fail, DB/Redis fail, no-updates, high error ratio va high latency alertlari expected label/annotation bilan evaluate bo‘ladi

## Assumptions
- `admin/admin` hozircha ataylab o‘zgartirilmaydi; bu plan scope’idan chiqarildi.
- Hidden deployment stack saqlanadi, lekin repo monitoring assets bilan driftga yo‘l qo‘yilmaydi.
- `risk-first` ordering final tanlov sifatida qabul qilindi:
  - Phase 1: provisioning, validation, retention, alert hygiene, runbook
  - Phase 2: missing metrics implementation
  - Phase 3: dashboard split va final observability polish
- Implementer manual Grafana import’dan foydalanmaydi; provisioning yagona supported yo‘l bo‘ladi.
