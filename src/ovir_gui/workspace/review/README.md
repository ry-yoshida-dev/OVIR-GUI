# review

## Overview

How the user looks at the stored results: `ResultProfiles` switches the shown and compared profile and records which findings the user keeps, and `ReviewSettings` holds the criteria findings must pass (label mode of classifications, class minimums, duplicate suppression).

## Components

| Component | Description |
| --- | --- |
| [acceptance_change.py](./acceptance_change.py) | `AcceptanceChange` is one keeping or rejecting of findings as the rejections of each changed picture before and after, for undo and redo. |
| [picture_rejections.py](./picture_rejections.py) | `PictureRejections` holds the rejected findings of one picture before and after a change of acceptance. |
| [profiles.py](./profiles.py) | `ResultProfiles` switches the shown and compared result profile, forgets profiles and records which findings the user keeps, with undo and redo. |
| [settings.py](./settings.py) | `ReviewSettings` keeps the label mode of classifications and the class minimums and duplicate suppression of every task, and remembers them. |
