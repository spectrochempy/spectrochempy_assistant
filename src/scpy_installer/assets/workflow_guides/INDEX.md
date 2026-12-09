# SpectroChemPy workflows

Guides prepared against sources; workspace execution remains to be verified. Variants are conditional, never automatic treatments.

Read [the shared guidance](COMMON.md) before starting.

## General spectroscopy

| Workflow | Goal |
|---|---|
| [Import, inspect, and visualize](guides/general-import.md) | Understand a file before applying any processing. |
| [Correct a baseline](guides/general-baseline.md) | Separate background drift from the signal of interest. |
| [Integrate one or more bands](guides/general-integrate.md) | Measure areas over reproducible spectral regions. |
| [Smooth, differentiate, or normalize](guides/general-preprocess.md) | Choose preprocessing for a stated analytical purpose. |
| [Explore a series with PCA](guides/general-pca.md) | Summarize variability and inspect observations and spectral contributions. |
| [Build a PLS calibration](guides/general-pls.md) | Relate spectra to a reference quantity with separate validation. |
| [Explore a mixture with MCR-ALS](guides/general-mcr.md) | Decompose a series under scientifically justified constraints. |
| [Save and resume an analysis](guides/general-save.md) | Preserve scientific objects and an executable document. |

## NMR

| Workflow | Goal |
|---|---|
| [Open and display an NMR FID or processed spectrum](guides/nmr-open.md) | Identify the data domain and obtain a faithful display. |
| [Turn a FID into a 1D NMR spectrum](guides/nmr-fid1d.md) | Build traceable 1D processing and inspect phase. |
| [NMR baseline correction and integration](guides/nmr-quantify.md) | Measure resonances after checking phase and background. |
| [Process and explore a 2D NMR acquisition](guides/nmr-2d.md) | Transform a qualified acquisition and inspect its components. |
| [Measure recovery and estimate an apparent T1](guides/nmr-t1.md) | Relate signed areas to experimental recovery delays. |
| [Analyze a CP contact-time series](guides/nmr-cp.md) | Measure band evolution and compare buildup models. |
| [Measure a PFG diffusion coefficient](guides/nmr-pfg.md) | Fit resonance attenuation under diffusion weighting. |
| [Build and verify a DOSY map](guides/nmr-dosy.md) | Relate resonances to diffusion while checking the inversion. |
| [Process an MQMAS acquisition](guides/nmr-mqmas.md) | Obtain a sheared map with explicit isotropic-axis conventions. |
| [Process an STMAS acquisition](guides/nmr-stmas.md) | Build an STMAS map with verified indirect timing. |
| [Select and process Multiplex SPAM data](guides/nmr-spam.md) | Extract a recorded coherence and build a sheared map. |

## IRIS

| Workflow | Goal |
|---|---|
| [Start IRIS analysis of an adsorption series](guides/iris-adsorption.md) | Reconstruct a series using a justified adsorption kernel. |
| [Choose and discuss IRIS regularization](guides/iris-regularization.md) | Explore the tradeoff between residual error and roughness. |
| [Explore a kinetic distribution with IRIS](guides/iris-kinetics.md) | Test whether a first-order response describes spectral evolution. |
| [Compare IRIS kernels, grids, and solvers](guides/iris-compare.md) | Assess sensitivity to analysis assumptions. |
| [Prepare a custom IRIS kernel](guides/iris-custom.md) | Define a response law when built-in kernels do not apply. |
