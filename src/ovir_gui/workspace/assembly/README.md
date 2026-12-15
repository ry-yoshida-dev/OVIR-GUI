# assembly

## Overview

Construction of the workspace: `WorkspaceBuilder` creates every part over one data directory and connects them, and hands them to the `Workspace` facade as `WorkspaceParts`.

## Components

| Component | Description |
| --- | --- |
| [builder.py](./builder.py) | `WorkspaceBuilder` creates the parts of a workspace, restores what they remember and connects them. |
| [parts.py](./parts.py) | `WorkspaceParts` holds the connected parts of one workspace. |
