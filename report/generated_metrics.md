# Generated simulation metrics

- Symbol rate: 25.00 MBd
- Data rate: 100.0 Mb/s
- RRC alpha 0.35 occupied bandwidth: 33.75 MHz
- Exact-expression Eb/N0 for BER 1e-5: 13.4345 dB
- Equivalent Es/N0: 19.4551 dB
- Equivalent occupied-bandwidth SNR, alpha 0.35: 18.1518 dB
- Receiver cascade gain: 26.300 dB
- Receiver cascade NF: 3.4777 dB
- Input Eb/N0 implied by -90 dBm and 100 Mb/s at 290 K: 3.9752 dB
- Output Eb/N0 after receiver NF: 0.4975 dB
- Required additional received power: 12.9371 dB
- Required received power with this receiver: -77.0629 dBm

## Bandwidths
- alpha 0.01: 25.25 MHz
- alpha 0.35: 33.75 MHz
- alpha 0.5: 37.5 MHz
- alpha 1.0: 50.0 MHz

## Receiver cascade
| Stage | Gain/loss (dB) | NF (dB) | cumulative gain (dB) | cumulative NF (dB) |
|---|---:|---:|---:|---:|
| Input attenuator | -2.0 | 2.00 | -2.00 | 2.00 |
| Qorvo TQP3M9037 LNA | 19.4 | 0.62 | 17.40 | 2.62 |
| RF bandpass filter | -2.0 | 2.00 | 15.40 | 2.65 |
| ADI ADL5350 mixer | -6.8 | 6.50 | 8.60 | 2.88 |
| IF bandpass filter | -2.0 | 2.00 | 6.60 | 3.05 |
| ADI ADL5240 PGA | 19.7 | 2.90 | 26.30 | 3.48 |

## Constellation/impairment metrics
- Target/reference EVM: 10.67% (-19.44 dB)
- Physical output EVM: 48.06% (-6.36 dB)
- D1 amplitude mismatch EVM with AWGN: 10.89% (-19.26 dB)
- D2 phase mismatch EVM with AWGN: 10.65% (-19.46 dB)
- D3 phase noise realization sigma: 10.471 deg; EVM 35.70% (-8.95 dB)

