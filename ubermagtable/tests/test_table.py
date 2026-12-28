import numpy as np
import pandas as pd
import pytest

import ubermagtable as ut
from ubermagtable.testing.table import *  # noqa: F403

# === helper functions for fixtures ===


def _table_energy_minimisation_factory(**kwargs):
    """Create sample tables for energy minimisation.

    Parameters
    ----------
    kwargs
        Keyword arguments to control the table reading function in the adapter class,
        e.g. to control column renaming.
    """

    def table_from_file(filename, /, x=None, rename=True):
        # micromagneticdata.plugins.read_table function that adapters need to provide
        # `rename` has no effect in this implementation
        data = pd.DataFrame(
            {"E": 1e-19, "mx": 0, "my": 0, "mz": 1, "iteration": 1}, index=[0]
        )
        units = {"E": "J", "mx": "", "my": "", "mz": "", "iteration": ""}
        return ut.Table(data, units, x=x)

    return table_from_file("", **kwargs)


# TODO: setting tmin = 0 breaks the lshift test; is this a real problem or unrealistic
# data?
def _table_llg_factory(**kwargs):
    """Create sample tables for time integration.

    Parameters
    ----------
    kwargs
        Keyword arguments to control the table reading function in the adapter class,
        e.g. to control column renaming.
    """

    def table_from_file(filename, /, x=None, rename=True):
        # micromagneticdata.plugins.read_table function that adapters need to provide
        # `rename` has no effect in this implementation
        n = 20
        ts = np.linspace(1e-9 / n, 1e-9, n)
        data = pd.DataFrame(
            {
                "t": ts,
                "E": np.linspace(-2e-18, -3e-18, n),
                "mx": np.sin(ts),
                "my": np.cos(ts),
                "mz": np.zeros_like(ts),
            }
        )
        units = {"t": "s", "E": "J", "mx": "", "my": "", "mz": ""}
        return ut.Table(data, units, x=x)

    return table_from_file("", **kwargs)


# === fixtures for testing.table ===
#
# Adapter modules must implement the same set of fixtures. Unsupported tests
# can be skipped by calling `pytest.skip(...)` in the fixtures.


@pytest.fixture
def table_llg_factory():
    """LLG tables."""
    return _table_llg_factory


@pytest.fixture
def table_minimisation_factory():
    return _table_energy_minimisation_factory


@pytest.fixture
def table_hysteresis_factory():
    pytest.skip("Hysteresis not implemented.")


@pytest.fixture(params=[_table_energy_minimisation_factory, _table_llg_factory])
def table_factory(request):
    """Energy minimisation or LLG tables."""
    return request.param


@pytest.fixture
def table_llg_25ps():
    """LLG data with tmax=25ps."""
    data = pd.DataFrame(
        {
            "t": [25e-12],
            "mx": [1],
        }
    )
    units = {"t": "s", "mx": ""}
    return ut.Table(data, units, x="t")


@pytest.mark.parametrize("step", [1.0, 1e-9, 1e-12, -1e-9])
@pytest.mark.parametrize("samples", [[0, 1, 3, 4], [0, 1, 1, 2]])
@pytest.mark.parametrize("operation", ["dx", "rfft"])
def test_rejects_uneven_spacing(step, samples, operation):
    table = ut.Table(
        pd.DataFrame({"t": np.array(samples) * step, "mx": [0, 1, 0, -1]}),
        {"t": "s", "mx": ""},
        x="t",
    )
    with pytest.raises(ValueError, match="spacing is not even"):
        if operation == "dx":
            _ = table.dx
        else:
            table.rfft()


@pytest.mark.parametrize("step", [1.0, 1e-9, 1e-12])
def test_rfft_accepts_uniform_spacing(step):
    times = np.linspace(step, 8 * step, 8)
    values = np.sin(2 * np.pi * np.arange(8) / 4)
    table = ut.Table(
        pd.DataFrame({"t": times, "mx": values}), {"t": "s", "mx": ""}, x="t"
    )
    assert table.dx == pytest.approx(step, rel=1e-12, abs=0)
    spectrum = table.rfft()
    np.testing.assert_allclose(spectrum.data["f"], np.fft.rfftfreq(8, step), atol=0)
    assert spectrum.data["f"].iloc[np.argmax(np.abs(spectrum.data["ft_mx"]))] == (
        pytest.approx(1 / (4 * step), rel=1e-12, abs=0)
    )
    restored = spectrum.irfft()
    np.testing.assert_allclose(restored.data["t"], times, atol=0)
    np.testing.assert_allclose(restored.data["mx"], values, atol=1e-15)


def test_dx_accepts_uniform_descending_spacing():
    table = ut.Table(pd.DataFrame({"t": np.linspace(8e-9, 1e-9, 8)}), {"t": "s"}, x="t")
    assert table.dx == pytest.approx(-1e-9, rel=1e-12, abs=0)
