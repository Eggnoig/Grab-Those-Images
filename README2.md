# Image Labeler

`ImageLabeler.py` renames JPEG images across a collection of chapter folders using one continuous number sequence and a chapter prefix.

The **Export...** tab in `gui.py` also uses this numbering. CBZ export puts the page number first, as in `00001_CH1.jpg`, so readers can sort entries by filename. The archive supports JPEG, PNG, and WebP. It applies the size filter before numbering and leaves the original files in place.

For example, images in `Chapter 1` are numbered first with the prefix `CH1_`, followed by images in `Chapter 2` with the prefix `CH2_`, and so on. The chapter prefix uses the number in the folder name; folders without a number use their position in the naturally sorted folder list. The image sequence does not restart when the script enters a new folder.

## Requirements

- Python 3.9 or newer
- No third-party packages are required

## Expected folder layout

Create one main folder containing the chapter folders:

```text
My Book/
├── Chapter 1/
│   ├── page 1.jpg
│   └── page 2.jpg
├── Chapter 2/
│   ├── scan 1.jpeg
│   └── scan 2.jpg
└── Chapter 10/
    └── final page.jpg
```

The script processes every immediate subfolder of the selected main folder. Images must be directly inside those subfolders; nested folders are not scanned.

## Usage

Open a terminal in the folder containing `ImageLabeler.py`.

### Preview the changes

Run a dry run before renaming anything:

```bash
python3 ImageLabeler.py "/path/to/My Book" --dry-run
```

On Windows, the command may be:

```powershell
py ImageLabeler.py "C:\path\to\My Book" --dry-run
```

The preview displays each current path and its proposed new filename without changing any files.

### Rename the images

After checking the preview, run the command without `--dry-run`:

```bash
python3 ImageLabeler.py "/path/to/My Book"
```

On Windows:

```powershell
py ImageLabeler.py "C:\path\to\My Book"
```

### Rename and collect copies in one folder

Use `--copy-to` followed by a relative folder name to keep the renamed images in
their chapter folders and also place copies together in a folder inside the main
folder:

```bash
python3 ImageLabeler.py "/path/to/My Book" --copy-to "Labeled Images"
```

On Windows:

```powershell
py ImageLabeler.py "C:\path\to\My Book" --copy-to "Labeled Images"
```

Preview both the renames and copies by combining `--copy-to` with `--dry-run`:

```bash
python3 ImageLabeler.py "/path/to/My Book" --copy-to "Labeled Images" --dry-run
```

During a dry run, the script prints every planned rename and copy. It does not
rename files, copy images, or create the destination folder.

## Result

Using the example layout above, the result will be:

```text
My Book/
├── Chapter 1/
│   ├── CH1_00001.jpg
│   └── CH1_00002.jpg
├── Chapter 2/
│   ├── CH2_00003.jpg
│   └── CH2_00004.jpg
└── Chapter 10/
    └── CH10_00005.jpg
```

With `--copy-to "Labeled Images"`, the chapter folders still contain the renamed
images and an additional consolidated folder is created:

```text
My Book/
├── Chapter 1/
│   ├── CH1_00001.jpg
│   └── CH1_00002.jpg
├── Chapter 2/
│   ├── CH2_00003.jpg
│   └── CH2_00004.jpg
├── Chapter 10/
│   └── CH10_00005.jpg
└── Labeled Images/
    ├── CH1_00001.jpg
    ├── CH1_00002.jpg
    ├── CH2_00003.jpg
    ├── CH2_00004.jpg
    └── CH10_00005.jpg
```

The copy destination must be a relative path inside the main folder. When
`--copy-to` is used, that destination is excluded from the list of chapter
folders, including on later runs.

Names use at least five digits. If there are more than 99,999 images, the width increases automatically.

## Sorting behavior

Folder names and image names are sorted naturally. This means:

```text
Chapter 1
Chapter 2
Chapter 10
```

instead of the alphabetical order `Chapter 1`, `Chapter 10`, `Chapter 2`.

The same sorting rule is applied to the image filenames within each chapter.

## Supported images

The script processes files ending in:

- `.jpg`
- `.jpeg`

Matching is case-insensitive, so `.JPG` and `.JPEG` also work. Other file types are left unchanged. JPEG files using the `.jpeg` extension are renamed with the `.jpg` extension; the image data itself is not modified or converted.

SVG files are ignored: they are not renamed or copied.

## Safety notes

- Back up important images before performing a bulk rename.
- Always use `--dry-run` first and verify the displayed order.
- The script will not overwrite an unrelated file that already has a planned destination name.
- Copied images will not overwrite files already present in the copy destination.
- Temporary filenames are used during the rename to prevent numbered files from colliding with one another.

## Help

Display the built-in command help with:

```bash
python3 ImageLabeler.py --help
```
