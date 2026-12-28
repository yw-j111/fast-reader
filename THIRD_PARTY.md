# Dependency notices

The proposed source license for Fast Reader 0.1.0 is [GNU AGPL version 3](LICENSE), SPDX `AGPL-3.0-only`. External packages and models retain their own terms. This source tree contains no wheels, model weights or fonts.

| Direct dependency | Upstream license or notice |
| --- | --- |
| [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) | AGPL v3 or Artifex commercial terms. This checkout uses the AGPL option. |
| [RapidOCR](https://github.com/RapidAI/RapidOCR/blob/main/python/MODEL_LICENSES.md) | Apache-2.0. PaddleOCR detection, recognition and orientation models have separate provenance in the upstream model notices. |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | MIT |
| [OpenCV Python headless](https://github.com/opencv/opencv-python) | Packaging and native components have separate notices. See the wheel licenses and third-party notices. |
| [NumPy](https://numpy.org/doc/stable/license.html) | BSD-3-Clause plus bundled library notices |
| [Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU |
| [python-docx](https://github.com/python-openxml/python-docx), [python-pptx](https://github.com/scanny/python-pptx), [openpyxl](https://pypi.org/project/openpyxl/) | MIT |
| [psutil](https://github.com/giampaolo/psutil) | BSD-3-Clause |

On Intel macOS the installer selects [ONNX Runtime 1.22.0](https://pypi.org/project/onnxruntime/1.22.0/#files) and [PyMuPDF 1.26.5](https://pypi.org/project/PyMuPDF/1.26.5/#files) for their x86-compatible wheels. See [requirements.txt](requirements.txt) for all direct pins.

This inventory covers direct dependencies. Before distributing a bundled runtime, review the actual transitive packages, native libraries and model notices for each target. Preserve their attribution and applicable license texts.
