from dataclasses import replace
from enum import StrEnum

from image_encoding import EncoderBackend, EncoderSettings


class ImagePooling(StrEnum):
    """
    How the tokens of the vision encoder become one image embedding, as profiles and sessions name it.

    Attributes
    ----------
    CLASS_TOKEN : str
        The class token; how CLIP was trained.
    ATTENTION : str
        Attention pooling of every patch token; how SigLIP was trained.
    PATCH_MEAN : str
        Mean of every patch token, which weighs every region alike and helps when the object is small or off-center.
    """

    CLASS_TOKEN = "class_token"
    ATTENTION = "attention"
    PATCH_MEAN = "patch_mean"

    @classmethod
    def trained_of(cls, backend: EncoderBackend) -> "ImagePooling":
        """
        Pooling a classifier family was trained with.

        Parameters
        ----------
        backend : EncoderBackend
            Classifier family.

        Returns
        -------
        ImagePooling
            ``CLASS_TOKEN`` for CLIP and ``ATTENTION`` for SigLIP.

        Raises
        ------
        ValueError
            If the encoder family does not classify.
        """
        match backend:
            case EncoderBackend.CLIP:
                return cls.CLASS_TOKEN
            case EncoderBackend.SIGLIP:
                return cls.ATTENTION
            case _:
                raise ValueError(f"{backend} is not a classifier family.")

    @classmethod
    def offered_by(cls, backend: EncoderBackend) -> frozenset["ImagePooling"]:
        """
        Poolings a classifier family offers.

        Parameters
        ----------
        backend : EncoderBackend
            Classifier family.

        Returns
        -------
        frozenset[ImagePooling]
            The trained pooling and ``PATCH_MEAN``.

        Raises
        ------
        ValueError
            If the encoder family does not classify.
        """
        return frozenset({cls.trained_of(backend), cls.PATCH_MEAN})

    @classmethod
    def from_encoder_settings(cls, encoder: EncoderSettings) -> "ImagePooling":
        """
        Pooling the settings of an encoder ask for.

        Parameters
        ----------
        encoder : EncoderSettings
            Encoder of a classifier.

        Returns
        -------
        ImagePooling
            ``PATCH_MEAN`` or the trained pooling of the family.

        Raises
        ------
        ValueError
            If the encoder family does not classify.
        """
        return cls.PATCH_MEAN if encoder.features.is_patch_mean_embedded else cls.trained_of(encoder.backend)

    def applied_to(self, encoder: EncoderSettings) -> EncoderSettings:
        """
        Ask an encoder for this pooling.

        Parameters
        ----------
        encoder : EncoderSettings
            Encoder of a classifier.

        Returns
        -------
        EncoderSettings
            Copy with the pooling.

        Raises
        ------
        ValueError
            If the family does not offer the pooling.
        """
        if self not in self.offered_by(encoder.backend):
            raise ValueError(f"{encoder.backend} does not offer the pooling {self}.")
        return replace(
            encoder, features=replace(encoder.features, is_patch_mean_embedded=self is ImagePooling.PATCH_MEAN)
        )
