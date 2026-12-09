# Secrets with sops (owner steps)

This repository holds only the sops configuration (`.sops.yaml`) and a placeholder example
(`example.yaml`). No secret value and no key is committed.

Owner steps on the server, not run by CI:
1. Install `sops` and `age`.
2. Keep the private age key on the server at `~/.config/sops/age/keys.txt` (never in git). The matching recipient is in `.sops.yaml`.
3. `.sops.yaml` holds the shared public age recipient (`docs/standards/age-recipient.txt`). Its private key must exist on the server only (owner step).
4. Copy `example.yaml` to `prod.enc.yaml`, fill in the real values, then run `sops -e -i prod.enc.yaml`.
5. Commit only the encrypted `prod.enc.yaml`.

Only files matching `deploy/secrets/*.enc.yaml` are encrypted by the creation rule.
