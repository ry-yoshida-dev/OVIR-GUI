from enum import Enum

from classification_format import AnnotationFormat as LabelAnnotationFormat
from classification_format import CsvLayout
from object_detection_format import AnnotationFormat as BoxAnnotationFormat
from segmentation_format import AnnotationFormat as MaskAnnotationFormat

from ...results import RecognitionTask
from ..pictures.identity import PictureIdentity
from .purpose import ExportPurpose


class ExportFormat(Enum):
    """
    File format results are exported to.

    Attributes
    ----------
    CSV : str
        One table: a row per finding, or per picture with every class score for classification.
    JSON : str
        One document with every picture and its findings, scores and mask outlines.
    COCO : str
        MS COCO boxes.
    YOLO : str
        YOLO boxes, one text file per picture.
    PASCAL_VOC : str
        Pascal VOC boxes, one XML file per picture.
    LABELME : str
        LabelMe rectangles, one JSON file per picture.
    CREATE_ML : str
        Create ML boxes.
    COCO_SEGMENTATION : str
        MS COCO instance segmentation with polygon outlines.
    YOLO_SEGMENTATION : str
        YOLO segmentation polygons of the largest region of every mask, one text file per picture.
    LABELME_SEGMENTATION : str
        LabelMe polygons, one JSON file per picture.
    MASK_PNG : str
        Instance and class label maps as PNG images.
    CLASS_COLUMNS_CSV : str
        Classification table with a ``1`` or ``0`` column per class.
    LABEL_LIST_CSV : str
        Classification table listing the classes of every picture in one column.
    HUGGING_FACE : str
        Hugging Face ``imagefolder`` with the pictures and their classes in ``metadata.jsonl``.
    PASCAL_VOC_IMAGE_SETS : str
        Pascal VOC classification image sets, a ``1`` or ``-1`` list per class.
    OPEN_IMAGES : str
        Open Images image-level labels.
    CLASS_FOLDERS : str
        Pictures copied into the folder of each predicted class.
    CROPPED_OBJECTS : str
        Box of every instance saved as its own image in one folder per class.
    """

    CSV = "csv"
    JSON = "json"
    COCO = "coco"
    YOLO = "yolo"
    PASCAL_VOC = "pascal_voc"
    LABELME = "labelme"
    CREATE_ML = "create_ml"
    COCO_SEGMENTATION = "coco_segmentation"
    YOLO_SEGMENTATION = "yolo_segmentation"
    LABELME_SEGMENTATION = "labelme_segmentation"
    MASK_PNG = "mask_png"
    CLASS_COLUMNS_CSV = "class_columns_csv"
    LABEL_LIST_CSV = "label_list_csv"
    HUGGING_FACE = "hugging_face"
    PASCAL_VOC_IMAGE_SETS = "pascal_voc_image_sets"
    OPEN_IMAGES = "open_images"
    CLASS_FOLDERS = "class_folders"
    CROPPED_OBJECTS = "cropped_objects"

    @property
    def label(self) -> str:
        """
        Name shown to the user.

        Returns
        -------
        str
            E.g. ``"MS COCO (JSON)"``.
        """
        match self:
            case ExportFormat.CSV:
                return "CSV"
            case ExportFormat.JSON:
                return "JSON"
            case ExportFormat.COCO:
                return "MS COCO boxes (JSON)"
            case ExportFormat.YOLO:
                return "YOLO boxes (TXT)"
            case ExportFormat.PASCAL_VOC:
                return "Pascal VOC (XML)"
            case ExportFormat.LABELME:
                return "LabelMe rectangles (JSON)"
            case ExportFormat.CREATE_ML:
                return "Create ML (JSON)"
            case ExportFormat.COCO_SEGMENTATION:
                return "MS COCO segmentation (JSON)"
            case ExportFormat.YOLO_SEGMENTATION:
                return "YOLO segmentation (TXT)"
            case ExportFormat.LABELME_SEGMENTATION:
                return "LabelMe polygons (JSON)"
            case ExportFormat.MASK_PNG:
                return "Mask images (PNG)"
            case ExportFormat.CLASS_COLUMNS_CSV:
                return "Column per class, 1/0 (CSV)"
            case ExportFormat.LABEL_LIST_CSV:
                return "Label list (CSV)"
            case ExportFormat.HUGGING_FACE:
                return "Hugging Face imagefolder (JSONL)"
            case ExportFormat.PASCAL_VOC_IMAGE_SETS:
                return "Pascal VOC image sets (TXT)"
            case ExportFormat.OPEN_IMAGES:
                return "Open Images image labels (CSV)"
            case ExportFormat.CLASS_FOLDERS:
                return "Folder per class"
            case ExportFormat.CROPPED_OBJECTS:
                return "Cropped objects per class"

    @property
    def purpose(self) -> ExportPurpose:
        """
        What the format gives the user.

        Returns
        -------
        ExportPurpose
            Purpose the format is offered under.
        """
        match self:
            case ExportFormat.CROPPED_OBJECTS:
                return ExportPurpose.CROPS
            case ExportFormat.CLASS_FOLDERS:
                return ExportPurpose.CLASS_FOLDERS
            case _:
                return ExportPurpose.ANNOTATIONS

    @property
    def group_label(self) -> str:
        """
        Heading the format is listed under among the formats of its purpose.

        Returns
        -------
        str
            ``"Tables"`` for CSV and JSON, ``"Training formats"`` for the other annotations, empty otherwise.
        """
        match self.purpose:
            case ExportPurpose.ANNOTATIONS if self in (ExportFormat.CSV, ExportFormat.JSON):
                return "Tables"
            case ExportPurpose.ANNOTATIONS:
                return "Training formats"
            case _:
                return ""

    @property
    def tasks(self) -> frozenset[RecognitionTask]:
        """
        Tasks whose results the format can hold.

        Returns
        -------
        frozenset[RecognitionTask]
            Supported tasks.
        """
        match self:
            case ExportFormat.CSV | ExportFormat.JSON:
                return frozenset(RecognitionTask)
            case (
                ExportFormat.COCO
                | ExportFormat.YOLO
                | ExportFormat.PASCAL_VOC
                | ExportFormat.LABELME
                | ExportFormat.CREATE_ML
                | ExportFormat.CROPPED_OBJECTS
            ):
                return frozenset({RecognitionTask.DETECTION, RecognitionTask.SEGMENTATION})
            case (
                ExportFormat.COCO_SEGMENTATION
                | ExportFormat.YOLO_SEGMENTATION
                | ExportFormat.LABELME_SEGMENTATION
                | ExportFormat.MASK_PNG
            ):
                return frozenset({RecognitionTask.SEGMENTATION})
            case (
                ExportFormat.CLASS_COLUMNS_CSV
                | ExportFormat.LABEL_LIST_CSV
                | ExportFormat.HUGGING_FACE
                | ExportFormat.PASCAL_VOC_IMAGE_SETS
                | ExportFormat.OPEN_IMAGES
                | ExportFormat.CLASS_FOLDERS
            ):
                return frozenset({RecognitionTask.CLASSIFICATION})

    @property
    def is_confidence_supported(self) -> bool:
        """
        Whether the format can carry confidences.

        Returns
        -------
        bool
            True for tables, COCO, YOLO, Hugging Face, Open Images and cropped objects.
        """
        match self:
            case (
                ExportFormat.CSV
                | ExportFormat.JSON
                | ExportFormat.COCO
                | ExportFormat.YOLO
                | ExportFormat.COCO_SEGMENTATION
                | ExportFormat.YOLO_SEGMENTATION
                | ExportFormat.HUGGING_FACE
                | ExportFormat.OPEN_IMAGES
                | ExportFormat.CROPPED_OBJECTS
            ):
                return True
            case _:
                return False

    @property
    def is_written_per_picture(self) -> bool:
        """
        Whether the format writes the labels or images of every picture in files of their own.

        Returns
        -------
        bool
            True for YOLO, Pascal VOC, LabelMe, mask images, cropped objects and class folders; False for the formats
            writing one file for every picture.
        """
        match self:
            case (
                ExportFormat.YOLO
                | ExportFormat.PASCAL_VOC
                | ExportFormat.LABELME
                | ExportFormat.YOLO_SEGMENTATION
                | ExportFormat.LABELME_SEGMENTATION
                | ExportFormat.MASK_PNG
                | ExportFormat.CROPPED_OBJECTS
                | ExportFormat.CLASS_FOLDERS
            ):
                return True
            case _:
                return False

    @property
    def is_picture_file_needed(self) -> bool:
        """
        Whether the format refers to picture files, so video frames are saved as images first.

        Returns
        -------
        bool
            True for every annotation format and class folders; cropped objects read the pictures themselves.
        """
        match self:
            case ExportFormat.CSV | ExportFormat.JSON | ExportFormat.CROPPED_OBJECTS:
                return False
            case _:
                return True

    @property
    def is_picture_copied(self) -> bool:
        """
        Whether the writer of the format copies the picture files itself.

        Returns
        -------
        bool
            True for Hugging Face and class folders.
        """
        return self in (ExportFormat.HUGGING_FACE, ExportFormat.CLASS_FOLDERS)

    @property
    def picture_identity(self) -> PictureIdentity:
        """
        What the format refers to a picture by.

        Returns
        -------
        PictureIdentity
            Path for tables, file name for single files naming every picture and for copied pictures, stem otherwise.
        """
        match self:
            case ExportFormat.CSV | ExportFormat.JSON | ExportFormat.CLASS_COLUMNS_CSV | ExportFormat.LABEL_LIST_CSV:
                return PictureIdentity.PATH
            case (
                ExportFormat.COCO
                | ExportFormat.CREATE_ML
                | ExportFormat.COCO_SEGMENTATION
                | ExportFormat.HUGGING_FACE
                | ExportFormat.CLASS_FOLDERS
            ):
                return PictureIdentity.FILE_NAME
            case _:
                return PictureIdentity.STEM

    @property
    def box_annotation_format(self) -> BoxAnnotationFormat | None:
        """
        Box format of ``object_detection_format`` writing this format.

        Returns
        -------
        BoxAnnotationFormat | None
            ``None`` for formats that are not box formats.
        """
        match self:
            case ExportFormat.COCO:
                return BoxAnnotationFormat.COCO
            case ExportFormat.YOLO:
                return BoxAnnotationFormat.YOLO
            case ExportFormat.PASCAL_VOC:
                return BoxAnnotationFormat.PASCAL_VOC
            case ExportFormat.LABELME:
                return BoxAnnotationFormat.LABELME
            case ExportFormat.CREATE_ML:
                return BoxAnnotationFormat.CREATEML
            case _:
                return None

    @property
    def mask_annotation_format(self) -> MaskAnnotationFormat | None:
        """
        Mask format of ``segmentation_format`` writing this format.

        Returns
        -------
        MaskAnnotationFormat | None
            ``None`` for formats that are not mask formats of ``segmentation_format``.
        """
        match self:
            case ExportFormat.COCO_SEGMENTATION:
                return MaskAnnotationFormat.COCO
            case ExportFormat.YOLO_SEGMENTATION:
                return MaskAnnotationFormat.YOLO
            case ExportFormat.LABELME_SEGMENTATION:
                return MaskAnnotationFormat.LABELME
            case _:
                return None

    @property
    def label_annotation_format(self) -> LabelAnnotationFormat | None:
        """
        Classification format of ``classification_format`` writing this format.

        Returns
        -------
        LabelAnnotationFormat | None
            ``None`` for formats that are not classification formats of ``classification_format``.
        """
        match self:
            case ExportFormat.CLASS_COLUMNS_CSV | ExportFormat.LABEL_LIST_CSV:
                return LabelAnnotationFormat.CSV
            case ExportFormat.HUGGING_FACE:
                return LabelAnnotationFormat.HUGGING_FACE
            case ExportFormat.PASCAL_VOC_IMAGE_SETS:
                return LabelAnnotationFormat.PASCAL_VOC
            case ExportFormat.OPEN_IMAGES:
                return LabelAnnotationFormat.OPEN_IMAGES
            case _:
                return None

    @property
    def csv_layout(self) -> CsvLayout | None:
        """
        Column layout of a classification CSV table.

        Returns
        -------
        CsvLayout | None
            ``None`` for formats that are not classification CSV tables.
        """
        match self:
            case ExportFormat.CLASS_COLUMNS_CSV:
                return CsvLayout.BINARY
            case ExportFormat.LABEL_LIST_CSV:
                return CsvLayout.LABEL_LIST
            case _:
                return None

    @classmethod
    def of_task(cls, task: RecognitionTask) -> tuple["ExportFormat", ...]:
        """
        List the formats offered for a task.

        Parameters
        ----------
        task : RecognitionTask
            Task of the exported results.

        Returns
        -------
        tuple[ExportFormat, ...]
            Formats in declaration order.
        """
        return tuple(export_format for export_format in cls if task in export_format.tasks)
