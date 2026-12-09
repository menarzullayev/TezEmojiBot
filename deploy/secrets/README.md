# Secrets with sops (owner steps)

This repository holds only the sops configuration (`.sops.yaml`) and a placeholder example
(`example.yaml`). No secret value and no key is committed.

Owner steps on the server, not run by CI:
1. Install `sops` and `age`.
2. Create the age key: `age-keygen -o ~/.config/sops/age/keys.txt` (keep the private key out of git).
3. Put the public key into `.sops.yaml` in place of `age1REPLACE_WITH_OWNER_PUBLIC_KEY`, in a commit.
4. Copy `example.yaml` to `prod.enc.yaml`, fill in the real values, then run `sops -e -i prod.enc.yaml`.
5. Commit only the encrypted `prod.enc.yaml`.

Only files matching `deploy/secrets/*.enc.yaml` are encrypted by the creation rule.
