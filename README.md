# Genshin Impact Battle Chronicle Extractor

This script scrapes the Genshin Impact character roster, equipment, stats, and talents from the HoYoLAB Battle Chronicle using a provided JSON file containing HoYoLAB authentication cookies.

## Features
- Extracts character roster data including base stats, total stats, weapon details, artifact sets, and learned talents.
- Handles multi-account support by binding cookies to specific game roles.
- Fetches data in chunks to handle large rosters efficiently.

## Prerequisites
- Python 3.7 or newer.
- Install dependencies: pip install -r requirements.txt
- The script requires the 'requests' and 'pandas' libraries.

## Installation

Clone the repository and run the script directly (assuming the script is named `battle-chronicles-extract.py`):

```bash
# Navigate to the project directory
cd /home/maskop/Projects/battle-chronicles-extract

# Execute the script
python3 battle-chronicles-extract.py [arguments]
```

## Usage

The script accepts arguments to specify the cookie file, output path, and account filter.

First go to battle chronicles, there click on the extension and select export and export as JSON (will be copied to your clipboard). From there use one of these methods to continue.

### Basic Usage (Uses default 'cookies.json' and outputs to 'genshin_roster_full.json')

```bash
python3 battle-chronicles-extract.py
```

### Specifying a Cookie File

Use a specific JSON file for authentication cookies:

```bash
python3 battle-chronicles-extract.py /path/to/your_cookies.json
```

### Custom Output File

Specify a custom output path:

```bash
python3 battle-chronicles-extract.py /path/to/cookies.json -o my_custom_roster.json
```

### Filtering by UID

If you have multiple accounts bound, specify a unique UID to target:

```bash
python3 battle-chronicles-extract.py /path/to/cookies.json --uid 713743871
```

### Input via Standard Input (Pipe)

Pipe the cookies JSON data directly to the script:

```bash
cat /path/to/cookies.json | python3 battle-chronicles-extract.py -
```

## Compatibility & Disclaimer

**Compatibility:** This extractor is recommended for use with Firefox. It is the only tool I have tested this approach with: https://cookie-editor.com/.

**Disclaimer:** This project is not affiliated with miHoYo. Use this script entirely at your own risk.

**Developer Note:** This project was created by an AI agent as a side project, as I do not possess strong Python skills (I am more proficient in C and C++).
