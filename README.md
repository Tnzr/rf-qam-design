# AI-Based End-to-End 16-QAM RF System Design

**Course:** EEEL 6439  
**Instructor:** Dr. Elias Alwan  
**Institution:** Florida International University

Educational end-to-end RF communication-system design project: Gray-mapped 16-QAM modulation, root-raised-cosine pulse shaping, 90 dB path loss, commercial receiver cascade noise budget, I/Q mismatch, phase noise, EVM, and an interactive browser-based optimizer.

## Live interactive simulator

**Launch the webapp:** <https://tnzr.github.io/rf-qam-design/>

The simulator is a static HTML/CSS/JavaScript application. It requires no backend or build step and exposes transmit power, path loss, antenna gain, data rate, temperature, roll-off, component presets, passive losses, I/Q mismatch, and phase jitter.

![Optimized webapp](figures/webapp_optimized.png)

## Repository contents

| Path | Purpose |
|---|---|
| `index.html`, `webapp/` | Interactive RF link optimizer and visual analysis app |
| `notebooks/` | Executed Jupyter notebooks for BER, RRC spectra, receiver noise, and EVM impairments |
| `report/RF_End_to_End_QAM_Report.pdf` | Submission-ready design report |
| `report/RF_End_to_End_QAM_Report.tex` | Report source |
| `figures/` | Generated plots and diagrams used in the report/app |
| `scripts/qam_rf_simulation.py` | Python simulation and figure-generation implementation |
| `scripts/qam16_project.m` | MATLAB-compatible reference implementation |
| `scripts/create_notebooks.py` | Rebuilds and executes the educational notebooks |
| `demo/` | Narrated presentation video, slides, captions, and generation scripts |

## Educational notebook path

1. [`01_16QAM_BER_and_Link_Budget.ipynb`](notebooks/01_16QAM_BER_and_Link_Budget.ipynb) — exact BER expression, required \(E_b/N_0\), and thermal-noise feasibility.
2. [`02_RRC_Pulse_Shaping_and_Spectra.ipynb`](notebooks/02_RRC_Pulse_Shaping_and_Spectra.ipynb) — pulse shapes, spectra, and bandwidth versus roll-off.
3. [`03_Receiver_Cascade_Noise_Figure.ipynb`](notebooks/03_Receiver_Cascade_Noise_Figure.ipynb) — Friis cascade, cumulative noise figure, and link margin.
4. [`04_EVM_IQ_Mismatch_and_Phase_Noise.ipynb`](notebooks/04_EVM_IQ_Mismatch_and_Phase_Noise.ipynb) — EVM impact of amplitude mismatch, phase mismatch, and phase noise.

Run locally:

```bash
python3 -m pip install numpy matplotlib jupyter
jupyter notebook notebooks/
```

## Key engineering finding

The specified default \(-90\) dBm receive power cannot support uncoded 100 Mb/s 16-QAM at BER \(10^{-5}\) under thermal noise. Even before receiver noise figure, the input \(E_b/N_0\) is only about 3.98 dB versus the required 13.43 dB. Closing the link requires antenna gain, higher transmit power, lower path loss, lower data rate, coding gain, or a combination of those mechanisms.

## Report and demo

- [PDF report](report/RF_End_to_End_QAM_Report.pdf)
- [Narrated demo video](demo/RF_QAM_demo_presentation.mp4)
- [Demo slides](demo/RF_QAM_demo_slides.pdf)
- [YouTube captions](demo/RF_QAM_demo_captions.srt)
- Hosted video: <https://youtu.be/TmyWfGEzGws>

## Scan to open

| GitHub repository | Interactive simulator |
|---|---|
| ![GitHub QR](assets/github_repo_qr.png) | ![Webapp QR](assets/webapp_qr.png) |

## Reproduce figures and report assets

```bash
python3 scripts/qam_rf_simulation.py
python3 scripts/create_notebooks.py
```

The static app can also be launched locally:

```bash
python3 -m http.server 4173
# open http://localhost:4173/
```

## License

Educational use. Verify current vendor datasheets before using component values in hardware.
