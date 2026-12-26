# classes

## Overview

Classes of each task: `ClassWorkbench` edits them by class id with their phrases, reference images and drawings, keeping the `TaskClasses` of every task and every edit as a `ClassChange` between two `ClassState`s to undo and redo, `PicturePromptEditor` edits the drawings on pictures with undo and redo, `SavedClassSets` saves the classes as named class sets and loads them back, `ClassFile` reads the classes of a file the user loads, and `PromptAssembler` builds the prompt of a model from them as a `PromptPreparation`.

## Components

| Component | Description |
| --- | --- |
| [change.py](./change.py) | `ClassChange` holds one edit of the classes with what undoing and redoing it brings back. |
| [file.py](./file.py) | `ClassFile` reads a class set archive or a class list file into the edit replacing the classes of the current task. |
| [picture_prompt_editor.py](./picture_prompt_editor.py) | `PicturePromptEditor` edits the exemplar boxes and object marks drawn on pictures with undo and redo, remembers them and recognizes the shown picture again when the model reads them. |
| [prompt_assembler.py](./prompt_assembler.py) | `PromptAssembler` builds the prompt of a model from the classes, reference images and drawings, asking approval to skip classes it cannot query. |
| [prompt_preparation.py](./prompt_preparation.py) | `PromptPreparation` holds the prompt built from the classes, or why none could be built. |
| [saved_sets.py](./saved_sets.py) | `SavedClassSets` lists, reads, writes, renames, deletes and imports the class sets saved in the data directory, ties the classes of a task to the set they were saved as, and tells the views of every change. |
| [state.py](./state.py) | `ClassState` holds the classes of one task at one moment with the class set they belonged to. |
| [task.py](./task.py) | `TaskClasses` holds the classes, reference images, drawings, class set and edit history of one task. |
| [workbench.py](./workbench.py) | `ClassWorkbench` edits the classes of the current task with their phrases and reference images by class id, keeps the exemplar boxes and object marks drawn for them on pictures, tracks their class set, and undoes and redoes the edits; every task keeps its own. |
