import argparse
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from .run_options import RunOptions


class RunCommandLine:
    """
    Arguments of ``ovir-gui run``, which recognizes media and exports the results without the web server.

    The values of tasks, export formats and devices are listed here rather than read from their types, which import
    the model libraries; tests keep both in step.
    """

    PROGRAM: ClassVar[str] = "ovir-gui run"
    TASKS: ClassVar[tuple[str, ...]] = ("classification", "detection", "segmentation")
    DEVICES: ClassVar[tuple[str, ...]] = ("auto", "cpu", "cuda", "mps")
    EXPORT_FORMATS_BY_TASKS: ClassVar[dict[str, tuple[str, ...]]] = {
        "every task": ("csv", "json"),
        "detection, segmentation": ("coco", "yolo", "pascal_voc", "labelme", "create_ml", "cropped_objects"),
        "segmentation": ("coco_segmentation", "yolo_segmentation", "labelme_segmentation", "mask_png"),
        "classification": (
            "class_columns_csv",
            "label_list_csv",
            "hugging_face",
            "pascal_voc_image_sets",
            "open_images",
            "class_folders",
        ),
    }
    DEFAULT_EXPORT_FORMAT: ClassVar[str] = "csv"
    PRESET_SEPARATOR: ClassVar[str] = "/"
    CLASS_SEPARATOR: ClassVar[str] = ","

    def __init__(self, default_data_directory: Path) -> None:
        """
        Define the arguments.

        Parameters
        ----------
        default_data_directory : Path
            Data directory of the GUI read unless ``--data-dir`` names another.
        """
        self._default_data_directory: Path = default_data_directory
        formats: str = "\n".join(
            f"  {tasks}: {', '.join(names)}" for tasks, names in self.EXPORT_FORMATS_BY_TASKS.items()
        )
        self._parser: argparse.ArgumentParser = argparse.ArgumentParser(
            prog=self.PROGRAM,
            description="Recognize images and videos and export the results without starting the web server. "
            + "Options left out take the settings last used in the GUI with the same data directory: task, model "
            + "and its options, classes, frame step, class minimums, duplicate suppression and label mode. "
            + "The data directory is only read; the GUI's open media, results and session stay as they are.",
            epilog=f"export formats:\n{formats}\n\nexamples:\n"
            + '  ovir-gui run ~/images --task detection --classes "cat,dog" --export coco --out ./export\n'
            + "  ovir-gui run clip.mp4 --task segmentation --preset sam3/original --frame-step 10 --out ./masks\n"
            + "  ovir-gui run ~/images --classes person --min-confidence 0.5 --export yolo --out ./people",
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        self._parser.add_argument("paths", nargs="+", type=Path, help="images, videos or folders to recognize")
        self._parser.add_argument(
            "--out",
            required=True,
            type=Path,
            metavar="FOLDER",
            help="folder receiving the export; with both images and videos, they go to its images/ and videos/",
        )
        self._parser.add_argument(
            "--task",
            choices=self.TASKS,
            default=None,
            help="recognition task (default: the task last chosen in the GUI)",
        )
        self._parser.add_argument(
            "--preset",
            default=None,
            metavar="FAMILY/NAME",
            help="model preset, e.g. owl_vit/v2_base_patch16 (default: the model last chosen for the task in the GUI)",
        )
        classes: argparse._MutuallyExclusiveGroup = self._parser.add_mutually_exclusive_group()
        classes.add_argument(
            "--classes",
            default=None,
            metavar="NAMES",
            help='comma-separated classes, each queried by its name, e.g. "cat,dog" '
            + "(default: the classes last used for the task in the GUI)",
        )
        classes.add_argument(
            "--classes-file",
            type=Path,
            default=None,
            metavar="FILE",
            help="class list with one class per line, written as name or 'name: prompt, prompt', "
            + "or a class set file (.ovirset) exported from the GUI",
        )
        classes.add_argument(
            "--class-set", default=None, metavar="NAME", help="class set saved in the GUI's data directory"
        )
        self._parser.add_argument(
            "--export",
            choices=[name for names in self.EXPORT_FORMATS_BY_TASKS.values() for name in names],
            default=self.DEFAULT_EXPORT_FORMAT,
            metavar="FORMAT",
            help=f"export format suiting the task, listed below (default {self.DEFAULT_EXPORT_FORMAT})",
        )
        self._parser.add_argument(
            "--frame-step",
            type=self._positive_integer,
            default=None,
            metavar="N",
            help="recognize every N-th frame of videos (default: the GUI's choice for the task)",
        )
        self._parser.add_argument(
            "--device", choices=self.DEVICES, default=None, help="compute device (default: the GUI's choice)"
        )
        self._parser.add_argument(
            "--min-confidence",
            type=self._confidence,
            default=None,
            metavar="VALUE",
            help="export only findings with at least this confidence, from 0 to 1, for every class; replaces the "
            + "minimums set in the GUI (default: the GUI's minimums)",
        )
        self._parser.add_argument(
            "--no-confidence", action="store_true", help="leave the confidences out of formats that hold them"
        )
        self._parser.add_argument(
            "--annotated-images", action="store_true", help="also save every exported picture with its findings drawn"
        )
        self._parser.add_argument(
            "--annotated-videos", action="store_true", help="also save every exported video with its findings drawn"
        )
        self._parser.add_argument(
            "--data-dir",
            type=Path,
            default=None,
            help="data directory of the GUI whose settings are reused "
            + f"(default ./{default_data_directory.name}, as for the GUI)",
        )
        self._parser.add_argument(
            "--no-saved-settings",
            action="store_true",
            help="start from the default settings instead of those saved by the GUI",
        )

    def parse(self, arguments: Sequence[str]) -> RunOptions:
        """
        Read the arguments following ``run``.

        Parameters
        ----------
        arguments : Sequence[str]
            Arguments after the ``run`` subcommand.

        Returns
        -------
        RunOptions
            What to recognize and export.
        """
        namespace: argparse.Namespace = self._parser.parse_args(list(arguments))
        given_paths: list[Path] = namespace.paths
        paths: tuple[Path, ...] = tuple(path.expanduser().resolve() for path in given_paths)
        for path in paths:
            if not path.exists():
                self._parser.error(f"{path} does not exist")
        preset_text: str | None = namespace.preset
        preset: tuple[str, str] | None = None if preset_text is None else self._preset_of(preset_text)
        classes_text: str | None = namespace.classes
        class_names: tuple[str, ...] = (
            ()
            if classes_text is None
            else tuple(name.strip() for name in classes_text.split(self.CLASS_SEPARATOR) if name.strip())
        )
        if classes_text is not None and not class_names:
            self._parser.error("--classes lists no class")
        classes_file: Path | None = None if namespace.classes_file is None else namespace.classes_file.expanduser()
        if classes_file is not None and not classes_file.is_file():
            self._parser.error(f"--classes-file {classes_file} is not a file")
        data_directory: Path | None = namespace.data_dir
        output_directory: Path = namespace.out
        task: str | None = namespace.task
        class_set_name: str | None = namespace.class_set
        export_format: str = namespace.export
        frame_step: int | None = namespace.frame_step
        device: str | None = namespace.device
        minimum_confidence: float | None = namespace.min_confidence
        is_saved_settings_ignored: bool = namespace.no_saved_settings
        is_confidence_left_out: bool = namespace.no_confidence
        is_annotated_image_saved: bool = namespace.annotated_images
        is_annotated_video_saved: bool = namespace.annotated_videos
        if is_saved_settings_ignored and class_set_name is not None:
            self._parser.error("--class-set reads the data directory, which --no-saved-settings leaves out")
        return RunOptions(
            paths=paths,
            output_directory=output_directory.expanduser().resolve(),
            data_directory=(
                self._default_data_directory if data_directory is None else data_directory.expanduser().resolve()
            ),
            export_format=export_format,
            task=task,
            preset=preset,
            class_names=class_names,
            classes_file=None if classes_file is None else classes_file.resolve(),
            class_set_name=class_set_name,
            frame_step=frame_step,
            device=device,
            minimum_confidence=minimum_confidence,
            is_saved_settings_used=not is_saved_settings_ignored,
            is_confidence_included=not is_confidence_left_out,
            is_annotated_image_saved=is_annotated_image_saved,
            is_annotated_video_saved=is_annotated_video_saved,
        )

    def _preset_of(self, text: str) -> tuple[str, str]:
        family, separator, name = text.partition(self.PRESET_SEPARATOR)
        if not separator or not family.strip() or not name.strip():
            self._parser.error(f"--preset must be written FAMILY{self.PRESET_SEPARATOR}NAME, got {text!r}")
        return family.strip(), name.strip()

    @staticmethod
    def _positive_integer(text: str) -> int:
        value: int = int(text)
        if value < 1:
            raise argparse.ArgumentTypeError(f"must be at least 1, got {value}")
        return value

    @staticmethod
    def _confidence(text: str) -> float:
        value: float = float(text)
        if not 0.0 <= value <= 1.0:
            raise argparse.ArgumentTypeError(f"must be from 0 to 1, got {text}")
        return value
