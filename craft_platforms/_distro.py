# This file is part of craft-platforms.
#
# Copyright 2024 Canonical Ltd.
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Lesser General Public License version 3, as
# published by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranties of MERCHANTABILITY,
# SATISFACTORY QUALITY, or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License along
# with this program.  If not, see <http://www.gnu.org/licenses/>.
"""Distribution related utilities."""

from __future__ import annotations

import contextlib
import dataclasses
import typing
from typing import List, Union, cast

import distro
from typing_extensions import Self


@typing.runtime_checkable
class BaseName(typing.Protocol):
    """A protocol for any class that can be used as an OS base.

    This protocol exists as a backwards compatibility shim for the
    language used in craft-providers.
    """

    @property
    def name(self) -> str: ...

    @property
    def version(self) -> str: ...


def _get_series_tuple(version_str: str) -> tuple[Union[int, str], ...]:
    """Convert a version string into a version tuple."""
    parts = typing.cast(List[Union[str, int]], version_str.split("."))
    # Try converting each part to an integer, leaving as a string if not doable.
    for idx, part in enumerate(parts):
        with contextlib.suppress(ValueError):
            parts[idx] = int(part)
    return tuple(parts)


def _get_distro(base: Union[DistroBase, BaseName] | tuple[str, str]) -> str:
    """Get the distribution of a base."""
    if isinstance(base, DistroBase):
        return base.distribution
    if isinstance(base, BaseName):
        return base.name
    return base[0]


def _get_series(base: Union[DistroBase, BaseName] | tuple[str, str]) -> str:
    """Get the version of a base."""
    if isinstance(base, DistroBase):
        return base.series
    if isinstance(base, BaseName):
        return base.version
    return base[1]


def _is_distrobase_compatible(item: object) -> bool:
    """Check if the given object is compatible for comparison with a DistroBase."""
    if isinstance(item, (DistroBase, BaseName)):
        return True
    return (
        isinstance(item, tuple)
        and len(item) == 2  # noqa: PLR2004 (if it's a tuple, it'll be ('distro', 'series'))
        and isinstance(item[0], str)
        and isinstance(item[1], str)
    )


@dataclasses.dataclass(repr=True, frozen=True)
class DistroBase:
    """A linux distribution base."""

    distribution: str
    series: str

    def _ensure_bases_comparable(
        self,
        other: Union[DistroBase, BaseName] | tuple[str, str],
    ) -> None:
        """Ensure that these bases are comparable, raising an exception if not.

        :param other: Another distribution base.
        :raises: ValueError if the distribution bases are not comparable.
        """
        other_distro = _get_distro(other)
        if self.distribution != other_distro:
            raise ValueError(
                f"Different distributions ({self.distribution} and {other_distro}) do not have comparable versions.",
            )

    def __eq__(self, other: object, /) -> bool:
        if not _is_distrobase_compatible(other):
            return NotImplemented
        other = cast("DistroBase | BaseName | tuple[str, str]", other)
        other_distro = _get_distro(other)

        if self.distribution != other_distro:
            return False

        other_series = _get_series(other)
        # The series is allowed to be more specific on one side.
        return all(
            this_part == other_part
            for this_part, other_part in zip(
                self.series.split("."), other_series.split(".")
            )
        )

    def __hash__(self) -> int:
        # __eq__ allows a less-specific series to match a more-specific one (e.g.
        # "12" == "12.1"), stopping its zip() at the shorter series. The first
        # dot-separated component is therefore the only part always compared,
        # and the only part guaranteed to be shared by any two equal DistroBases.
        # Hashing on more than that (e.g. the full series) would give equal
        # objects different hashes, breaking Python's hash/eq contract.
        return hash((self.distribution, self.series.split(".")[0]))

    def __lt__(self, other: object) -> bool:
        if not _is_distrobase_compatible(other):
            return NotImplemented
        other = cast("DistroBase | BaseName | tuple[str, str]", other)
        self._ensure_bases_comparable(other)
        other_version = _get_series(other)
        if self.series == "devel" or other_version == "devel":
            return self.series != "devel" and other_version == "devel"
        self_version_tuple = _get_series_tuple(self.series)
        other_version_tuple = _get_series_tuple(other_version)

        if not self._compare_precheck(self_version_tuple, other_version_tuple):
            raise ValueError(f"{self} and {other} are incompatible for comparison.")
        return self_version_tuple < other_version_tuple  # ty: ignore[unsupported-operator], checked above

    def __le__(self, other: object) -> bool:
        if not _is_distrobase_compatible(other):
            return NotImplemented
        other = cast("DistroBase | BaseName | tuple[str, str]", other)
        self._ensure_bases_comparable(other)
        other_version = _get_series(other)
        if self.series == "devel" or other_version == "devel":
            return other_version == "devel"
        self_version_tuple = _get_series_tuple(self.series)
        other_version_tuple = _get_series_tuple(other_version)

        if not self._compare_precheck(self_version_tuple, other_version_tuple):
            raise ValueError(f"{self} and {other} are incompatible for comparison.")
        return self_version_tuple <= other_version_tuple  # ty: ignore[unsupported-operator], checked above

    def __gt__(self, other: object) -> bool:
        if not _is_distrobase_compatible(other):
            return NotImplemented
        other = cast("DistroBase | BaseName | tuple[str, str]", other)
        self._ensure_bases_comparable(other)
        other_version = _get_series(other)
        if self.series == "devel" or other_version == "devel":
            return other_version != "devel"
        self_version_tuple = _get_series_tuple(self.series)
        other_version_tuple = _get_series_tuple(other_version)

        if not self._compare_precheck(self_version_tuple, other_version_tuple):
            raise ValueError(f"{self} and {other} are incompatible for comparison.")
        return self_version_tuple > other_version_tuple  # ty: ignore[unsupported-operator], checked above

    def __ge__(self, other: object) -> bool:
        if not _is_distrobase_compatible(other):
            return NotImplemented
        other = cast("DistroBase | BaseName | tuple[str, str]", other)
        self._ensure_bases_comparable(other)
        other_version = _get_series(other)
        if self.series == "devel" or other_version == "devel":
            return self.series == "devel"
        self_version_tuple = _get_series_tuple(self.series)
        other_version_tuple = _get_series_tuple(_get_series(other))

        if not self._compare_precheck(self_version_tuple, other_version_tuple):
            raise ValueError(f"{self} and {other} are incompatible for comparison.")
        return self_version_tuple >= other_version_tuple  # ty: ignore[unsupported-operator], checked above

    @classmethod
    def _compare_precheck(
        cls, lhs: tuple[int | str, ...], rhs: tuple[int | str, ...]
    ) -> bool:
        return all(type(left) is type(right) for left, right in zip(lhs, rhs))

    @classmethod
    def from_str(cls, base_str: str) -> Self:
        """Parse a distribution string to a DistroBase.

        :param base_str: A distribution string (e.g. "ubuntu@24.04")
        :returns: A DistroBase of this string.
        :raises: ValueError if the string isn't of the appropriate format.
        """
        # "devel" is an exception and corresponds to `ubuntu@devel`
        if base_str == "devel":
            return cls("ubuntu", "devel")

        if base_str.count("@") != 1:
            raise ValueError(
                f"Invalid base string {base_str!r}. Format should be '<distribution>@<series>'",
            )
        distribution, _, series = base_str.partition("@")
        return cls(distribution, series)

    @classmethod
    def from_linux_distribution(cls, distribution: distro.LinuxDistribution) -> Self:
        """Convert a distro package's LinuxDistribution object to a DistroBase.

        :param distribution: A LinuxDistribution from the distro package.
        :returns: A matching DistroBase object.
        """
        return cls(distribution=distribution.id(), series=distribution.version())

    def __str__(self) -> str:
        return f"{self.distribution}@{self.series}"

    @classmethod
    def from_host(cls) -> Self:
        """Get the Linux distribution where this process is running."""
        return cls.from_linux_distribution(distro.LinuxDistribution())


def is_ubuntu_like(distribution: Union[distro.LinuxDistribution, None] = None) -> bool:
    """Determine whether the given distribution is Ubuntu or Ubuntu-like.

    :param distribution: Linux distribution info object, or None to use the host system.
    :returns: A boolean noting whether the given distribution is Ubuntu or Ubuntu-like.
    """
    if distribution is None:
        distribution = distro.LinuxDistribution()
    if distribution.id() == "ubuntu":
        return True
    distros_like = distribution.like().split()
    return "ubuntu" in distros_like
