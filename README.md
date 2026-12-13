# YouTube Automation Starter

This workspace contains a simple folder-based automation starter for preparing videos for YouTube upload.

## What it does
- Scans the input folder for supported video files
- Copies them into the output folder
- Builds a title, description, and tags from the config
- Optionally creates a thumbnail
- Keeps the actual upload disabled by default for safety

## Folders
- input/: place your video files here
- output/: processed files are copied here

## Setup
1. Put your video files in the input folder.
2. Edit config.json to customize title, description, tags, and upload behavior.
3. Install dependencies:
   - `pip install -r requirements.txt`
4. Run the script:
   - `python main.py`

## Live Web App (PWA)
- **Live URL:** https://youtube-automation-topaz.vercel.app (deployed from `mobile/` via [vercel.json](vercel.json))

## Notes
- The upload step is intentionally disabled by default.
- To enable real YouTube upload later, you can wire the script to the YouTube Data API with OAuth credentials.
