from dataclasses import dataclass
from io import BytesIO


@dataclass(frozen=True)
class DimensionLimits:
    min_width: int | None = None
    max_width: int | None = None
    min_height: int | None = None
    max_height: int | None = None

    def __post_init__(self):
        for axis in ("width", "height"):
            minimum = getattr(self, f"min_{axis}")
            maximum = getattr(self, f"max_{axis}")
            if any(value is not None and value < 1 for value in (minimum, maximum)):
                raise ValueError(f"Enter a positive whole number for {axis} limits.")
            if minimum is not None and maximum is not None and minimum > maximum:
                raise ValueError(f"Minimum {axis} must be at most maximum {axis}.")

    @property
    def active(self):
        return any(value is not None for value in vars(self).values())

    def matches(self, width, height):
        return (
            (self.min_width is None or width >= self.min_width)
            and (self.max_width is None or width <= self.max_width)
            and (self.min_height is None or height >= self.min_height)
            and (self.max_height is None or height <= self.max_height)
        )

    def allows(self, content, filename):
        if not self.active:
            return True

        from PIL import Image

        try:
            with Image.open(BytesIO(content)) as image:
                width, height = image.size
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            print(f"[SKIP] {filename}: could not read image dimensions ({error})")
            return False

        if not self.matches(width, height):
            print(f"[SKIP] {filename}: {width}x{height} is outside the image size limits")
            return False
        return True


def add_dimension_arguments(parser):
    group = parser.add_argument_group("optional image dimensions (inclusive, in pixels)")
    for bound in ("min", "max"):
        for axis in ("width", "height"):
            group.add_argument(f"--{bound}-{axis}", type=int, help=f"{bound}imum image {axis}")


def read_dimension_limits(parser, args):
    try:
        return DimensionLimits(args.min_width, args.max_width, args.min_height, args.max_height)
    except ValueError as error:
        parser.error(str(error))
