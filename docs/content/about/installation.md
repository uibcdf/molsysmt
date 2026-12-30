# Installation

MolSysMT is distributed through the 'uibcdf' conda channel.
If there is no reason to install the library from the source code, we highly recommend working with
conda.

```bash
conda install -c uibcdf molsysmt
```

## Reviewing the 0.26.0 source

MolSysMT 0.26.0 identifies the source for the documentation review.
The Conda command above selects a published package, which can differ
from this source. Use a development environment with Rust and the
runtime dependencies listed in `pyproject.toml`. Install a compatible
MolSysViewer source as described in {ref}`user-foundations-support-viewers`.

```bash
git clone --branch 0.26.0 https://git.uibcdf.org/MolI/molsysmt.git
cd molsysmt
python -m pip install --editable --no-deps .
```

Check the interpreter and both import paths in the notebook kernel.

```python
import sys
import molsysmt as msm
import molsysviewer as msv
from molsysviewer.viewer import View

print(sys.executable, msm.__version__, msm.__file__)
print(msv.__version__, msv.__file__)
```

## Using Jupyter notebooks

For molecular visualization with MolSysViewer in Jupyter, use
`ipykernel>=7.4.0` in the environment that runs your notebook kernel:

```bash
conda install -c conda-forge "ipykernel>=7.4.0" jupyterlab
```

The selected notebook kernel can use a different environment from the Jupyter
server. Check the kernel's version with `import ipykernel; ipykernel.__version__`
and restart it after an upgrade. Version 7.4.0 includes a
[shell-message transport correction](https://github.com/ipython/ipykernel/pull/1529)
that prevents a demonstrated cause of stalled notebook execution.

This is a notebook-host requirement. Headless molecular calculations do not
require Jupyter or ipykernel.
