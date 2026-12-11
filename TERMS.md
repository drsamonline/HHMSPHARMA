# Terms of Use (`TERMS.md`)

- **Version:** 1.0
- **Effective:** 2026-12-11
- **Owner / Licensor:** Dr. Sohil Momin (`sohilmomin2000@gmail.com`)

---

## 1. Scope

These Terms govern your use of `HHMSPHARMA` (`Combined Hospital & Pharmacy Management System`), distributed as source code and Windows LAN executables (`hms-pharmacy-server.exe` and `hms-pharmacy-client.exe`).

## 2. Licence

Your right to install and use the Software is governed strictly by the Proprietary Software Licence Agreement in `LICENSE`. Personal/evaluation use is permitted as stated in `LICENSE`; clinical or commercial deployment requires a separate written licence from the Licensor.

## 3. Acceptable Use & Facility Responsibilities

By deploying or using `HHMSPHARMA`, you agree:
- Not to redistribute, resell, sublicense, or offer the Software as a hosted multi-tenant service without written consent;
- Not to bypass authentication, RBAC controls, or `audit.db` triggers;
- That the deploying hospital or pharmacy is solely responsible for:
  - Operating within the documented SQLite WAL concurrency limit (`25` active concurrent users recommended; `50` hard ceiling);
  - Maintaining regular verified backups and off-machine copies of `server_data/`;
  - Lawful collection, consent, security, and retention of patient, clinical, and employee data under applicable Indian law (including the Digital Personal Data Protection Act, 2023 and IT Rules).

## 4. Privacy & Disclaimers

- Local-only data storage and privacy terms are set out in `PRIVACY.md`.
- Clinical, dispensing, and statutory accounting disclaimers are set out in `DISCLAIMER.md`. Both form part of these Terms.

## 5. Intellectual Property

The Software, UI design, schemas, and documentation remain the exclusive property of Dr. Sohil Momin. Third-party open-source dependencies remain the property of their respective authors under the licences recorded in `LICENSES.md` and `NOTICE`.

## 6. Limitation of Liability

To the maximum extent permitted by applicable law, the Software is provided "AS IS" without warranties of any kind. The Licensor is not liable for indirect, incidental, or consequential damages, clinical outcomes, statutory tax penalties, or data loss arising from hardware failure, improper shutdowns, or missing backups.

## 7. Governing Law

These Terms are governed by the laws of India.

## 8. Contact

Dr. Sohil Momin — `sohilmomin2000@gmail.com`
