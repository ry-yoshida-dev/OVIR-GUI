# counting

## Overview

Counts over the stored results of every open file, kept between requests: a file is counted again only when its results, its drawings or what the counts depend on changed, so showing the state of a long list stays fast while results arrive.

## Components

| Component | Description |
| --- | --- |
| [change_basis.py](./change_basis.py) | `ChangeBasis` is what decides, besides the stored results, whether those of a file are outdated. |
| [coverage.py](./coverage.py) | `FileCoverage` counts how many expected pictures of one file are recognized, outdated and failed. |
| [file_cache.py](./file_cache.py) | `FileCache` keeps one value per file until the version of the file or the shared context changes. |
| [finding_counter.py](./finding_counter.py) | `FindingCounter` counts findings of the results of each file, counting every stored result once, many of them ahead on another thread. |
