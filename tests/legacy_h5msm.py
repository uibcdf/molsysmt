"""Locating the preserved test-only H5MSM 0.4 inputs."""

from pathlib import Path


def legacy_h5msm_path(filename):
    return Path(__file__).parent / "form" / "file_h5msm" / "data" / "v04" / filename
