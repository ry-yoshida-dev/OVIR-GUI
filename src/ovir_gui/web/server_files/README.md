# server_files

## Overview

Access to files on the server machine: `DataDirectoryLock` gives one server the data directory, `ServerPath` resolves the paths of requests, `ServerFolders` limits them to the root folders given with `--root`, `DirectoryBrowser` lists folders to choose what to open, and `TemporaryUpload` keeps a file uploaded with a request while it is used.

## Components

| Component | Description |
| --- | --- |
| [data_directory_lock.py](./data_directory_lock.py) | `DataDirectoryLock` keeps a second server off a data directory. |
| [directory_browser.py](./directory_browser.py) | `DirectoryBrowser` lists folders, images and videos on the server so the browser can choose what to open, without the parent, links or shortcuts leading outside the root folders. |
| [server_folders.py](./server_folders.py) | `ServerFolders` refuses paths of the browser outside the root folders and the upload directory, and chooses where browsing and exports start. |
| [server_path.py](./server_path.py) | `ServerPath` resolves paths typed by the user or sent by an embedding page. |
| [temporary_upload.py](./temporary_upload.py) | `TemporaryUpload` writes a file uploaded with a request to a temporary directory removed after use. |
