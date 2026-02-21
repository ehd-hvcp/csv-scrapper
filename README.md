# CSV Scrapper

Classify companies from any CSV using Claude Code — no API key or separate billing needed. Uses your Claude Code subscription.

## Requirements

- Python installed
- [Claude Code](https://claude.ai/code) installed and logged in

## Usage

```bash
python classify.py input.csv --name "name" --url "website"
```

**Arguments:**

| Argument | Default | Description |
|----------|---------|-------------|
| `input` | *(required)* | Path to your input CSV |
| `--name` | `name` | Column containing company names |
| `--url` | `website` | Column containing website URLs |
| `--resume` | — | Pick up where you left off if interrupted |
| `--redo-errors` | — | Re-process rows that failed or got invalid categories |

**Output:** Creates `input_classified.csv` with two columns appended:
- `Category` — one of the 7 classification categories
- `Notes` — brief explanation

## Classification Categories

| Category | Description |
|----------|-------------|
| Health System | Large integrated health system or hospital network |
| Non-Profit | 501(c)(3) or equivalent non-profit organization |
| National Chain | For-profit operating nationally under corporate ownership |
| Franchise | Franchised model under a national brand |
| Regional | For-profit operating across multiple states or large region |
| Local Business | For-profit operating in a single market |
| Unknown | Cannot be determined |
