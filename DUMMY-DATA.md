# Dummy data

Refreshed 11 Dec 2026 so matching, flags, alerts and the State Guide strip give real results.

## What changed
- All dates moved forward 132 days (the data was built in late July), so "today" lines up again. Date of birth untouched.
- On Assignment nurses whose contract had run out now finish 1 to 10 weeks from today. Other ended Active contracts are Completed.
- Signed contracts that should already have started now start 1 to 6 weeks out (same length).
- Open jobs start 1 to 8 weeks out and run 13 weeks. Ward "Midwifezzz" renamed Midwifery.
- Two Charleville Aged Care jobs are now EN, so ENs have jobs to match.
- New VIC and NSW facilities (Mildura, Swan Hill, Bairnsdale, Broken Hill, Dubbo, Moree) with wards and 8 open jobs (RN and EN). Created by "Dummy data".
- 3 New Lead or Screening candidates set to Do Not Contact, to test that they are skipped.
- About 1 in 3 available candidates have "states open to" filled in.
- Flags sent to every consultant for the 8 new jobs (rippleNewJob run once).

## Matching change that came with it
Preferred regions are stored as names ("Pilbara", "Top End"). The matcher now works out each region's state, also counts states a nurse is open to, and skips states they have ruled out.

## Rolling back
A full copy of every touched table as it was before is in the `backup_20261211` schema (not exposed to the app). Copy rows back from there if needed. Do not delete the Supabase project.
