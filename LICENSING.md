# Licensing (`LICENSING.md`)

HHMSPHARMA is licensed software, not freeware. This page explains the evaluation,
what a licence key is, how activation works, and what to send when you want one.
The technical detail for the issuing side is kept off this repository on purpose.

## What you get without a key

Every fresh installation starts as an **evaluation copy** with **30 days** of full
use. The clock starts the first time the server runs, not when the files are
copied, and it is stored in `licence.json` next to `config.json` on the server PC.

While the evaluation runs, the client shows a reminder when you log in and then
every ten minutes. It is a reminder, not a limit: every module works.

After day 30, the server goes **read-only**. Reading, searching, printing and
backups keep working, so a clinic is never locked out of its own records. Saving
new work — a registration, a bill, a voucher — stops with a clear message until a
key is entered.

## What a licence key is

One line of text, issued to your hospital, locked to one machine:

```
HHMS1.<payload>.<signature>
```

The payload names your hospital, the machine it is bound to, the number of
workstations and an expiry date (or none, for a perpetual licence). The signature
is ECDSA P-256 over that payload. The server checks it against a public key built
into the software, so a key cannot be edited to change the name, the seats or the
date, and a key cannot be moved to another machine.

Nothing about this talks to the internet. There is no activation server, no phone
home and no account. Verification happens on your own server PC.

## How to activate

1. Log in as **System Administrator**.
2. Open **Admin → Licence…**
3. Read the **activation code** for this computer (five groups of four
   characters, for example `K7QM-3XPD-9RTB-2VHA-6NLE`) and use **Copy**.
4. Send that code to Dr. Momin with your hospital name, the number of
   workstations you need and the name you want on the licence.
5. Paste the key you receive into the same window and press **Activate**.

The window then shows the licensee, the expiry date and the workstation count.
The key is stored in `licence.json` and survives restarts, upgrades and restores
of the database.

## The activation code

It is a hash of identifiers that stay the same through normal use but differ
between machines: the Windows `MachineGuid` and the volume serial number of the
system drive. It changes if you reinstall Windows or move the data folder to a
different server PC. That is the point of it, and it is also the one support case
worth planning for.

## Moving to another server PC

A key is bound to the machine it was issued for. If the server PC is replaced,
reinstalled or its system drive is formatted, send the new activation code and ask
for the key to be re-issued for that machine. Keys are re-issued, not transferred:
the old one keeps working on the old machine, which is what you want if the old
server stays alive as a standby.

## What the licence covers

| | Evaluation | Licensed |
| :--- | :--- | :--- |
| Duration | 30 days from first run | As issued, or perpetual |
| Modules | All | All |
| Workstations | 1 | As issued, up to the configured ceiling |
| After expiry | Read-only, records intact | Runs to the expiry date |
| Writes after expiry | Blocked with a clear message | Not applicable |

The server still enforces the concurrency ceiling in `config.json`, so a licence
for 10 workstations on a server configured for 25 accepts 10 simultaneous logins.

## Getting a key

Write to **sohilmomin2000@gmail.com** with:

- the activation code from **Admin → Licence…**
- hospital or pharmacy name, as it should appear on the licence
- number of workstations
- billing name and address, if you need an invoice

## What a licence does not do

It does not diagnose, prescribe or calculate doses, and it does not replace a
qualified physician, pharmacist or Chartered Accountant. The clinical and
statutory notice in `DISCLAIMER.md` applies to licensed and evaluation copies
alike.
