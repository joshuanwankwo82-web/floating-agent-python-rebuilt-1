# Security — what Friday protects, and what it does not

Friday stores your API keys, memory, to-do data and profile locally and
encrypts them at rest with Fernet (AES128-CBC + HMAC, from the vetted
`cryptography` package — no hand-rolled crypto). This page states the
threat model honestly, because "encrypted" alone can oversell it.

## What is encrypted, and where

- Everything Friday saves (memory, settings/keys, to-do, clock data,
  profile, chat) is written as Fernet-encrypted blobs under Friday's
  memory folder (`~/.friday/` by default on Linux/macOS; a dot-folder in
  your user profile on Windows).
- The Fernet key lives in `key.bin` **inside that same folder**.

## What that protects against

- **Casual snooping**: someone opening the files in an editor, syncing
  them to a cloud folder in plaintext, or a leaked backup reading them.
  Without `key.bin` the blobs are not readable.
- On Windows, `key.bin` additionally gets an ACL lockdown so other local
  user accounts can't read it.

## What it does NOT protect against

- **Malware or other processes running as your user account.** Anything
  running as you can read `key.bin` and decrypt everything — no
  software, including Friday, can prevent that on a compromised account.
  This is a property of all local-storage designs; anyone who tells you
  otherwise is selling something.
- **Someone with administrator/root access**, or physical access to an
  unencrypted disk. Use full-disk encryption (BitLocker/FileVault/LUKS)
  for that threat.

## API keys

- Keys entered in Settings → Keys & Connect are stored encrypted at rest
  and are **never displayed back in full** — the panel shows only a
  masked, length-hinted form (`settings_store.mask_key()`).
- Keys are sent only to the provider endpoint each entry names (plus the
  model-list endpoints needed to populate pickers). Friday has no
  telemetry and ships no analytics.
- `.env`-style environment keys are read only where documented and are
  never mirrored into the settings store.

## Reporting a vulnerability

Open a GitHub issue marked **security** (or email the address in the
commit history) with reproduction steps. Please don't post exploit
details publicly before there's a fix.
