# Grade pass 1: D

Three unsupported statements in the collection README trigger the honesty cap (two or more invented claims cap at D); everything else is at A or B.

| Area | Grade | Main reason |
|---|---|---|
| Machine contract | A | rashid clean; every column described |
| Honesty | C | 3 unsupported statements (F1-F3); 11 claim checks hold |
| Documentation | B | no CRS implication (F4), no inappropriate uses (F6) |
| Access | A | 6/6 queries run on published URLs |
| Visuals | A | legible 3:2 thumbnail, three styles, legends match data |
| Organization | A | one dataset, one collection |
| Maintenance | B | one repo link 404 before push (F5) |
| Concision | A | no repetition |

A requirements: all met (registry waived). A+ not met: candid (F6).

## Findings

- F1 (invented): "4,402 facilities sourced only from S&P Capital IQ Pro are withheld". Fix: quote ICMM's wording.
- F2 (invented): "so the data browser shows no legend". Fix: drop the browser claim.
- F3 (invented): "Version 1 (September 2025) carries no licence". Fix: state what the v1 About sheet contains.
- F4 (minor): CRS implication missing from AGENTS.md. Fix: add a line on degrees and ST_Distance_Sphere.
- F5 (minor): sync.yml link 404 before the first push. Fix: push main.
- F6 (minor): no inappropriate uses. Fix: add them, tied to ICMM statements.

## Not checked

Nothing beyond the repo link that 404s until the push (facts: [facts.json](facts.json) /links/broken).
