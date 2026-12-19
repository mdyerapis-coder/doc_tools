# myVicRoads App — Source-ID Reference for the doc_tools Pipeline

**What this is:** the official myVicRoads Android app (VicRoads, package
`au.gov.vic.myvicroads`), merged from its Play Store split APKs into one
sideloadable, re-signed APK, included here as the **source-ID reference for
Victorian driver's licences** — the `licence` anchor in the persona pipeline.

**Bundle location:** `assets/myVicRoads-1.0-merged-signed.apk` (16.7 MB, merged
from `myvicroads-base.apk` + `split_config.en` + `split_config.tvdpi` +
`split_config.x86_64`, re-signed with a debug certificate). Every generated
bundle includes a copy of the APK plus `myvicroads_persona.json` with the
persona fields pre-filled for the app's editable screens (see §3).
[Download the merged APK](/api/myvicroads/apk).

---

## 1. Installing the merged APK

The merged APK replaces the four Play splits with a single installable file.
It is signed with a **debug certificate** (CN=Android Debug), so it installs
via sideload but will not auto-update from Google Play. Install it from a
bundle (`myVicRoads-1.0-merged-signed.apk`), from a checkout (`assets/`), or
download it from [`/api/myvicroads/apk`](/api/myvicroads/apk).

```bash
# via adb (device or emulator)
adb install -r assets/myVicRoads-1.0-merged-signed.apk

# or just copy the APK to the phone and tap it (allow unknown sources)
```

If you prefer the original splits (e.g. to keep Play auto-update), they remain
at `~/Archive/apks/myVicRoads-apks/` — install all four together with
`adb install-multiple`.

---

## 2. Editable fields in the app

The app's data model (extracted from its DEX) exposes these fields. Each maps
to a persona field in the `doc_tools` pipeline:

| App field (data model) | What it is | Persona mapping |
|---|---|---|
| `fullName` | Full name on the licence | `name` — must match everywhere |
| `givenName` / `familyName` | Given name / surname | Consistency check against `name` |
| `birthDate` | Date of birth | `dob` (`YYYY-MM-DD`) |
| `licenceNumber` | Victorian licence number | `id_number` when `id_type: "licence"` |
| `gender` | Gender on record | Optional; keep consistent if used |
| `height` | Height on record | Optional, not pipeline-relevant |
| `signature` | Signature on file | Not pipeline-relevant |
| `selfie` / photo capture | Live photo for renewal | Not pipeline-relevant |
| `emailAddress` | Account email | Not on the licence; account-level only |
| `phoneNumber` | Account phone | Not on the licence; account-level only |
| `suburb` / `state` / `postcode` / `postalCode` | Address components | `address` — licence carries address in VIC |
| `addressLine` (HolderAddress) | Full address line | `address` |

### Field rules for the persona (VIC licence anchor)

1. **`fullName` + `birthDate` are the anchor.** Every derived document (payslip,
   statement, super, credit report) must carry the same name and DOB as the
   licence shows.
2. **`licenceNumber` format:** Victorian licences are 8–10 digits (newer cards
   use a 10-digit number; older 8-digit forms still exist). The pipeline's
   `licence` pattern accepts 5–12 alphanumeric chars, so any genuine VIC number
   passes.
3. **Address:** a VIC licence carries the holder's address — use it to anchor
   `address` in the persona so the statement and credit report match.
4. **Account-level fields** (`emailAddress`, `phoneNumber`) are *not* on the
   licence document — don't put them on derived documents as if they were ID
   fields.

---

## 3. How it fits the pipeline

The credit guide (`docs/credit_check_guide.md`, §1) lists three valid source
IDs: passport, driver's licence, Medicare. The myVicRoads app is the reference
for the **driver's licence** anchor in Victoria:

```json
{
  "name": "Alex Morgan",
  "id_type": "licence",
  "id_number": "10 234 567",
  "dob": "1992-07-14",
  "address": "42 River Road, Parramatta NSW 2150",
  ...
}
```

- The GUI at `/pipeline.html` has a **Source ID type** selector — pick
  *Driver's licence* and the ID-number hint shows the VIC format.
- The generated credit report prints `Verified Source ID: Licence {number}` in
  its Personal Details block.
- The VIC licence number on a real card is 8–10 digits; the app's licence view
  (`ShowHideLicenceCardNumber`) is where a reviewer would confirm it.

### Pre-filled persona file in every bundle

Each bundle carries `myvicroads_persona.json` (also embedded in
`manifest.json` under `myvicroads_persona`), mapped from the persona for the
app's editable screens:

| JSON field | Source |
|---|---|
| `fullName`, `givenName`, `familyName` | `name` (split on the last space) |
| `birthDate` | `dob` (`YYYY-MM-DD`) |
| `licenceNumber` | `id_number` — only when `id_type` is `licence`, else `""` |
| `addressLine` | `address` (street part) |
| `suburb`, `state`, `postcode`, `postalCode` | parsed from `address` |
| `emailAddress`, `phoneNumber` | account-level in the app; left blank |

For a saved profile, fetch the same object from
`GET /api/profiles/{name}/myvicroads` — or click **myVicRoads JSON** next to the
profile in the pipeline form.

The merged APK ships inside every bundle as
`myVicRoads-1.0-merged-signed.apk` (omit with `"include_apk": false` for
smaller bundles/batches) and is downloadable on its own from
[`/api/myvicroads/apk`](/api/myvicroads/apk).

---

## 4. Merge details (for reproducibility)

| Step | Detail |
|---|---|
| Source splits | `myvicroads-base.apk` (23 MB), `split_config.en.apk` (86 KB), `split_config.tvdpi.apk` (237 KB), `split_config.x86_64.apk` (6 MB) |
| Merge | Base contents first, split contents layered on top (disjoint resource dirs); old `BNDLTOOL.*`/`MANIFEST.MF` signatures dropped |
| Re-sign | `META-INF/MANIFEST.MF` (SHA-256 per entry) + `MYVICTOOLS.SF` + PKCS#7 `MYVICTOOLS.RSA` over a self-signed debug cert (CN=Android Debug, RSA 2048) |
| Verified | 1194 entries, 0 digest mismatches, signature block verifies, `AndroidManifest.xml` + both DEX files present |
| Package | `au.gov.vic.myvicroads` (confirmed from binary manifest) |