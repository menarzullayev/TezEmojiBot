# Self-Hosted GitHub Actions Runner

Bu repo endi GitHub-hosted `ubuntu-latest` o‘rniga self-hosted runner label’lari bilan ishlaydi:

- `self-hosted`
- `linux`
- `x64`
- `tezemojibot`

Bu yondashuv GitHub Actions billing limitiga bog‘liqlikni kamaytiradi. Workflow sizning serverda ishlaydi, shuning uchun asosiy xarajat GitHub minutlari emas, balki o‘zingizning host resursingiz bo‘ladi.

## Prerequisites

Runner o‘rnatiladigan hostda quyidagilar bo‘lishi kerak:

- Docker daemon ishlayotgan bo‘lishi
- `python3`
- `pip`
- `ffmpeg`
- `pkg-config`
- Cairo development package (`pkg-config --exists cairo`)

Repo workflow’i startda `./scripts/assert_self_hosted_runner.sh` orqali shu dependency’larni tekshiradi.

## Install

1. GitHub’da repo ichida `Settings -> Actions -> Runners -> New self-hosted runner` ga kiring.
2. Linux `x64` runner tanlang va registration token oling.
3. Quyidagini ishga tushiring:

```bash
cd /home/faceid/.projects/bots/TezEmojiBot
chmod +x scripts/assert_self_hosted_runner.sh scripts/install_self_hosted_runner.sh
RUNNER_URL="https://github.com/menarzullayev/TezEmojiBot" \
RUNNER_TOKEN="<github-runner-token>" \
RUNNER_LABELS="tezemojibot" \
./scripts/install_self_hosted_runner.sh
```

4. Runner’ni service sifatida yoqing:

```bash
cd "$HOME/actions-runner/tezemojibot"
sudo ./svc.sh install "$(whoami)"
sudo ./svc.sh start
```

## Verify

GitHub UI’da runner `Idle` yoki `Active` holatda ko‘rinishi kerak. Hostda esa:

```bash
systemctl list-units --type=service | grep actions.runner
docker info
```

Workflow ishga tushganda repo’dagi `CI` joblari `self-hosted` runner’da bajariladi. Agar runner dependency tayyor bo‘lmasa, `Runner preflight` step aniq xabar bilan yiqiladi.

## Maintenance

- Runner update kerak bo‘lsa yangi release bilan `RUNNER_VERSION` ni yangilang.
- Runner service muammosida:

```bash
cd "$HOME/actions-runner/tezemojibot"
sudo ./svc.sh status
sudo ./svc.sh restart
```

- Hostda Docker access runner user uchun ochiq bo‘lishi kerak, aks holda integration job’dagi service containerlar start olmaydi.
