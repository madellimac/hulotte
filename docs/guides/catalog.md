# Use StreamPU and AFF3CT modules

StreamPU and AFF3CT already provide sources, channels, modems, codecs and error counters. Hulotte's catalog tells
how to use them in a chain.

```sh
hulotte module list
```

```text
streampu:
  Source_random  Random source producing frames of bits (0 or 1).
  Relayer        Copies its input to its output; useful as a neutral pipeline stage.
  Sink_NO        Sink that consumes frames and discards them.
aff3ct:
  Encoder_repetition_sys      Systematic repetition encoder.
  Decoder_repetition_std      Soft-input repetition decoder returning hard decisions.
  Modem_BPSK                  BPSK modulator and LLR demodulator.
  Channel_AWGN_LLR            Additive white Gaussian noise channel.
  Quantizer_pow2_fast         Fixed-point quantizer with a power-of-two scale.
  Quantizer_pow2              Fixed-point quantizer with a power-of-two scale and saturation, for hardware LLR formats.
  Source_random_fast          Fast random source of information bits (Mersenne Twister, SIMD).
  CRC_polynomial              Cyclic redundancy check: appends, removes or checks CRC bits.
  Encoder_polar               Non-systematic polar encoder.
  Decoder_polar_SC_naive      Successive cancellation (SC) polar decoder, reference implementation.
  Decoder_polar_SCL_naive     Successive cancellation list (SCL) polar decoder, reference implementation.
  Decoder_polar_SCL_naive_CA  CRC-aided SCL (CA-SCL) polar decoder, reference implementation.
  Monitor_BFER                Bit and frame error counter (BER/FER) with a stopping criterion.
  Decoder_NO                  Hard decision on LLRs without decoding; gives the BER of an uncoded link.
```

Show how to use one of them:

```sh
hulotte module add my_pipeline --type aff3ct --name Channel_AWGN_LLR
```

The command prints the include, the instantiation, and the tasks and sockets to bind (`module["task::socket"]`).
It writes no file. The entries of the polar codec explain how to build the frozen bits. The catalog is a set of
JSON files under `src/hulotte/catalog/`.

## Build with AFF3CT

AFF3CT embeds its own StreamPU. Install it, then configure the project with its root:

```sh
hulotte deps install --library aff3ct
cmake -S . -B build -DAFF3CT_ROOT=/path/to/dependencies/aff3ct
```

When `AFF3CT_ROOT` is set, it takes precedence and `STREAMPU_ROOT` is ignored. If `src/main.cpp` includes
`aff3ct.hpp` and `AFF3CT_ROOT` is not set, CMake stops at configuration with an explicit message (only `main.cpp`
is checked).

## Noise

AFF3CT passes the noise through the `CP` socket of the channel and of the demodulator: bind both to the same
`float` array holding the noise standard deviation (sigma). The socket holds one value per frame: one element
for one frame per execution, and `F` elements, all set to sigma, after `set_n_frames(F)`.
