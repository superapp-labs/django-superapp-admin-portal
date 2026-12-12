## Security
- A YAML import reads a base-60 number ("1:30:00", or `!!int 1:30`) as text. PyYAML's safe loader built it as an
  integer in time quadratic in its length, so one 5 MB upload of "1:0:0:…" held a worker for minutes. Other numbers
  still load as numbers.

## Upgrade notes
- A YAML import file's `1:30:00` is the text "1:30:00", no longer the integer 5400.
