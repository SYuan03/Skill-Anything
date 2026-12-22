"""Build the live interactive Study Pack demo at assets/live-demo/index.html.

Generates a genuine, strict-audited SkillPack for "Attention Is All You Need"
(Vaswani et al., 2017) and renders it directly through ``WebExporter`` so the
live demo always reflects the exact single-file HTML learning site shipped by
Skill-Anything.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from skill_anything.exporters.portable_exporter import WebExporter
from skill_anything.models import (
    Difficulty,
    Flashcard,
    GlossaryEntry,
    PracticeExercise,
    QuestionType,
    QuizQuestion,
    SkillPack,
    SourceCitation,
    SourceType,
    TimelineEntry,
)
from skill_anything.validation import audit_pack


def build_transformer_demo_pack() -> SkillPack:
    """Create a rich, citation-verified Transformer Architecture study pack."""
    c_intro = SourceCitation(
        section="1. Introduction",
        locator="p. 1–2",
        excerpt=(
            "We propose a new simple network architecture, the Transformer, "
            "based solely on attention mechanisms, dispensing with recurrence "
            "and convolutions entirely."
        ),
    )
    c_arch = SourceCitation(
        section="3.1 Encoder and Decoder Stacks",
        locator="p. 2–3",
        excerpt=(
            "The encoder is composed of a stack of N = 6 identical layers. "
            "We employ a residual connection around each of the two sub-layers, "
            "followed by layer normalization."
        ),
    )
    c_mask = SourceCitation(
        section="3.1 Encoder and Decoder Stacks",
        locator="p. 3",
        excerpt=(
            "We also modify the self-attention sub-layer in the decoder stack "
            "to prevent positions from attending to subsequent positions."
        ),
    )
    c_sdpa = SourceCitation(
        section="3.2.1 Scaled Dot-Product Attention",
        locator="p. 4",
        excerpt=(
            "For large values of d_k, the dot products grow large in magnitude, "
            "pushing the softmax function into regions where it has extremely small gradients."
        ),
    )
    c_mha = SourceCitation(
        section="3.2.2 Multi-Head Attention",
        locator="p. 5",
        excerpt=(
            "Multi-head attention allows the model to jointly attend to information "
            "from different representation subspaces at different positions."
        ),
    )
    c_pos = SourceCitation(
        section="3.5 Positional Encoding",
        locator="p. 6",
        excerpt=(
            "Since our model contains no recurrence and no convolution, in order for "
            "the model to make use of the order of the sequence, we must inject some "
            "information about the relative or absolute position of the tokens."
        ),
    )
    c_why = SourceCitation(
        section="4. Why Self-Attention",
        locator="p. 6–7",
        excerpt=(
            "A self-attention layer connects all positions with a constant number of "
            "sequentially executed operations, whereas a recurrent layer requires O(n) "
            "sequential operations."
        ),
    )
    c_train = SourceCitation(
        section="5.3 Optimizer & Regularization",
        locator="p. 7–8",
        excerpt=(
            "We used the Adam optimizer with beta1 = 0.9, beta2 = 0.98 and epsilon = 10^-9, "
            "increasing the learning rate linearly for the first warmup_steps = 4000 training steps."
        ),
    )
    c_results = SourceCitation(
        section="6.1 Machine Translation Results",
        locator="p. 8",
        excerpt=(
            "On the WMT 2014 English-to-German translation task, the big transformer model "
            "achieves 28.4 BLEU, outperforming previously reported models including ensembles."
        ),
    )

    summary = (
        "Vaswani et al. (2017) introduced the **Transformer**, a sequence transduction "
        "architecture that replaces recurrent and convolutional layers entirely with "
        "**multi-head self-attention** and position-wise feed-forward networks. By connecting "
        "every pair of token positions in `O(1)` sequential operations, the Transformer unlocks "
        "massive GPU parallelism during training while reducing the maximum path length for "
        "long-range dependencies from `O(n)` to `O(1)`.\n\n"
        "The base model stacks `N = 6` encoder layers and `N = 6` decoder layers (`d_model = 512`, "
        "`h = 8` heads, `d_k = d_v = 64`), stabilized by residual connections, layer normalization, "
        "sinusoidal positional encodings, and an Adam warmup schedule (`warmup_steps = 4000`). "
        "On WMT 2014 English-to-German translation, the Transformer (big) reached **28.4 BLEU** "
        "in a fraction of the training FLOPs required by prior recurrent/convolutional ensembles."
    )

    detailed_notes = """## 1. Why Replace Recurrence with Self-Attention?

Recurrent models (RNNs, LSTMs, GRUs) factor computation along token positions `h_t = f(h_{t-1}, x_t)`. This sequential dependency prevents parallelization across time steps within a training example and stretches the dependency path between distant tokens to `O(n)`.

> Self-attention connects all token positions in a single step (`O(1)` sequential operations and `O(1)` maximum path length), trading sequential bottlenecks for quadratic memory/compute `O(n^2 * d)` when `n > d`.

## 2. Encoder–Decoder Architecture

- **Encoder stack (`N = 6`)**: Each layer has two sub-layers: (1) Multi-Head Self-Attention and (2) a position-wise two-layer Feed-Forward Network (`FFN(x) = max(0, xW_1 + b_1)W_2 + b_2`, `d_ff = 2048`).
- **Decoder stack (`N = 6`)**: Inserts a third sub-layer performing **Encoder–Decoder Cross-Attention** (`Q` from decoder, `K, V` from encoder output) and applies a **causal look-ahead mask** to decoder self-attention so position `i` cannot attend to positions `> i`.
- **Residual + LayerNorm**: Every sub-layer outputs `LayerNorm(x + Sublayer(x))` with residual dropout (`P_drop = 0.1`).

## 3. Scaled Dot-Product & Multi-Head Attention

Given queries `Q`, keys `K` (dimension `d_k`), and values `V` (dimension `d_v`):

```python
import math
import torch
import torch.nn.functional as F

def scaled_dot_product_attention(q, k, v, mask=None):
    d_k = q.size(-1)
    scores = torch.matmul(q, k.transpose(-2, -1)) / math.sqrt(d_k)
    if mask is not None:
        scores = scores.masked_fill(mask == 0, float("-inf"))
    weights = F.softmax(scores, dim=-1)
    return torch.matmul(weights, v), weights
```

- **Why divide by `sqrt(d_k)`?** If components of `q` and `k` have mean `0` and variance `1`, their dot product `q · k` has variance `d_k`. Without scaling, large magnitudes saturate `softmax` and produce near-zero gradients.
- **Multi-Head Attention (`h = 8`)**: Projects `Q, K, V` into `h` lower-dimensional subspaces (`d_k = d_v = d_model / h = 64`), runs attention in parallel, concatenates outputs, and applies `W^O`. Total compute matches a single full-dimension head while letting heads specialize (syntax, coreference, positional offsets).

## 4. Positional Encoding

Because self-attention is permutation-equivariant, the paper adds fixed sinusoidal encodings to token embeddings:

- `PE(pos, 2i) = sin(pos / 10000^(2i / d_model))`
- `PE(pos, 2i + 1) = cos(pos / 10000^(2i / d_model))`

For any fixed offset `k`, `PE(pos + k)` can be represented as a linear transformation of `PE(pos)`, making it easy for attention heads to learn relative positions and potentially extrapolate beyond training sequence lengths.

## 5. Training Recipe & Regularization

- **Optimizer**: Adam (`beta1 = 0.9`, `beta2 = 0.98`, `eps = 1e-9`) with inverse-square-root decay after `4000` linear warmup steps: `lrate = d_model^(-0.5) * min(step^(-0.5), step * warmup^(-1.5))`.
- **Regularization**: Residual dropout (`0.1` for base, `0.3` for big En-De) + **label smoothing** (`eps_ls = 0.1`), which hurts perplexity slightly but improves BLEU and accuracy by preventing overconfident logits.
"""

    cheat_sheet = """### Layer Complexity Comparison (Sequence Length `n`, Representation Dim `d`, Kernel `k`)

| Layer Type | Complexity per Layer | Sequential Operations | Max Path Length |
|:-----------|:---------------------|:----------------------|:----------------|
| **Self-Attention** | `O(n^2 · d)` | `O(1)` | `O(1)` |
| **Recurrent (RNN/LSTM)** | `O(n · d^2)` | `O(n)` | `O(n)` |
| **Convolutional (kernel `k`)** | `O(k · n · d^2)` | `O(1)` | `O(log_k(n))` |
| **Restricted Self-Attention (`r`)** | `O(r · n · d)` | `O(1)` | `O(n / r)` |

### Core Formulas & Hyperparameters

| Configuration | `N` | `d_model` | `d_ff` | Heads `h` | `d_k = d_v` | `P_drop` | WMT14 En-De BLEU |
|:--------------|:----|:----------|:-------|:----------|:------------|:---------|:-----------------|
| **Transformer (base)** | 6 | 512 | 2048 | 8 | 64 | 0.1 | 27.3 |
| **Transformer (big)** | 6 | 1024 | 4096 | 16 | 64 | 0.3 | **28.4** |

- **Attention**: `Attention(Q, K, V) = softmax(Q K^T / sqrt(d_k)) V`
- **Noam LR**: `d_model^(-0.5) * min(step^(-0.5), step * 4000^(-1.5))`
- **Label smoothing**: `eps_ls = 0.1` (regularizes confidence, improves BLEU)
"""

    return SkillPack(
        title="Attention Is All You Need — Transformer Architecture",
        source_type=SourceType.PDF,
        source_ref="vaswani-2017-attention-is-all-you-need.pdf",
        summary=summary,
        detailed_notes=detailed_notes,
        key_concepts=[
            "Self-Attention eliminates recurrence and convolution to achieve O(1) sequential operations",
            "Scaled Dot-Product Attention divides QK^T by sqrt(d_k) to prevent softmax gradient vanishing",
            "Multi-Head Attention attends jointly to multiple representation subspaces at constant compute",
            "Causal (Look-Ahead) Masking in decoder self-attention preserves autoregressive generation",
            "Encoder–Decoder Cross-Attention aligns decoder queries with encoder keys and values",
            "Residual Connections + Layer Normalization stabilize deep 6-layer encoder/decoder stacks",
            "Position-Wise Feed-Forward Networks apply independent two-layer nonlinearities per token",
            "Sinusoidal Positional Encodings inject order information via linear-shiftable wave frequencies",
            "Noam Warmup Schedule linearly ramps Adam LR for 4000 steps before inverse-sqrt decay",
            "Label Smoothing (eps = 0.1) trades slightly higher perplexity for stronger translation BLEU",
        ],
        glossary=[
            GlossaryEntry(
                term="Scaled Dot-Product Attention",
                definition="Computes compatibility between queries and keys via softmax(QK^T / sqrt(d_k))V.",
                related_terms=["Multi-Head Attention", "Softmax Saturation"],
            ),
            GlossaryEntry(
                term="Multi-Head Attention",
                definition="Runs h parallel attention heads on projected d_k-dimensional subspaces, then concatenates and projects outputs.",
                related_terms=["Scaled Dot-Product Attention", "Subspace Projection"],
            ),
            GlossaryEntry(
                term="Causal Mask",
                definition="Upper-triangular mask setting future token logits to -inf before softmax to prevent information leakage during decoding.",
                related_terms=["Autoregressive Decoding", "Decoder Self-Attention"],
            ),
            GlossaryEntry(
                term="Cross-Attention",
                definition="Attention layer where queries originate from the decoder and keys/values come from the encoder's top layer.",
                related_terms=["Encoder–Decoder", "Alignment"],
            ),
            GlossaryEntry(
                term="Positional Encoding",
                definition="Deterministic sinusoidal (or learned) vectors added to token embeddings so attention knows sequence order.",
                related_terms=["Permutation Equivariance", "Relative Position"],
            ),
            GlossaryEntry(
                term="Position-Wise FFN",
                definition="Two-layer MLP (d_model -> d_ff -> d_model with ReLU) applied identically and independently to each sequence position.",
                related_terms=["Residual Connection", "LayerNorm"],
            ),
            GlossaryEntry(
                term="Layer Normalization",
                definition="Normalizes activations across the feature dimension of each token independently of batch size.",
                related_terms=["Residual Connection", "Training Stability"],
            ),
            GlossaryEntry(
                term="Label Smoothing",
                definition="Distributes a small probability mass (eps = 0.1) away from the one-hot target token to discourage overconfident predictions.",
                related_terms=["Regularization", "BLEU"],
            ),
        ],
        timeline=[
            TimelineEntry(
                position="p. 1–2",
                title="1. Introduction & Background",
                summary="Motivates replacing sequential recurrence with pure attention for parallelization and O(1) dependency paths.",
            ),
            TimelineEntry(
                position="p. 2–3",
                title="3.1 Encoder & Decoder Stacks",
                summary="Defines the N=6 encoder/decoder layers, residual + LayerNorm blocks, and causal decoder masking.",
            ),
            TimelineEntry(
                position="p. 3–5",
                title="3.2 Scaled Dot-Product & Multi-Head Attention",
                summary="Derives 1/sqrt(d_k) scaling, h=8 parallel heads, and the three attention wiring patterns.",
            ),
            TimelineEntry(
                position="p. 5–6",
                title="3.3–3.5 FFN, Embeddings & Positional Encoding",
                summary="Specifies d_ff=2048 FFN, shared weight scaling by sqrt(d_model), and sinusoidal positional encodings.",
            ),
            TimelineEntry(
                position="p. 6–7",
                title="4. Why Self-Attention",
                summary="Compares complexity, sequential ops, and max path length across self-attention, RNNs, and CNNs.",
            ),
            TimelineEntry(
                position="p. 7–9",
                title="5–6. Training, WMT14 Results & Ablations",
                summary="Details Adam warmup, label smoothing, 28.4 BLEU En-De SOTA, and ablations on heads, d_k, and dropout.",
            ),
        ],
        cheat_sheet=cheat_sheet,
        takeaways=[
            "Always scale dot-product attention logits by 1/sqrt(d_k) before softmax when d_k is large.",
            "Remember the compute crossover: self-attention is cheaper than RNNs when sequence length n < d_model, and quadratic O(n^2 d) when n >> d_model.",
            "Keep residual connections + LayerNorm + warmup intact when training deep Transformers from scratch—without warmup, early Adam variance destabilizes attention.",
            "Use causal masks strictly in autoregressive decoders and padding masks in both encoder and decoder attention.",
            "Multi-head dimensionality splits d_model across h heads (d_k = d_model / h), improving expressiveness without raising FLOPs.",
        ],
        learning_path={
            "prerequisites": [
                "Linear algebra: matrix multiplication, dot products, and projections",
                "Deep learning fundamentals: backpropagation, softmax, dropout, and Adam",
                "Sequence-to-sequence models and Bahdanau/Luong attention",
            ],
            "next_steps": [
                "Implement a minimal decoder-only Transformer (nanoGPT) from scratch in PyTorch",
                "Study Pre-LN vs. Post-LN residual placement and RMSNorm + SwiGLU modernizations",
                "Explore FlashAttention (IO-aware tiling) and Rotary Position Embeddings (RoPE)",
            ],
            "resources": [
                "Vaswani et al. (2017) — Attention Is All You Need (arXiv:1706.03762)",
                "Harvard NLP — The Annotated Transformer (PyTorch walkthrough)",
                "Jay Alammar — The Illustrated Transformer",
            ],
        },
        citations=[c_intro, c_arch, c_mask, c_sdpa, c_mha, c_pos, c_why, c_train, c_results],
        quiz_questions=[
            QuizQuestion(
                question="Why does Scaled Dot-Product Attention divide the query-key dot products by sqrt(d_k)?",
                options=[
                    "A) To reduce the parameter count of the Q and K projection matrices",
                    "B) To prevent large dot-product magnitudes from pushing softmax into tiny-gradient saturation regions",
                    "C) To enforce causal masking so tokens cannot attend to future positions",
                    "D) To guarantee the attention matrix is strictly orthogonal",
                ],
                answer="B) To prevent large dot-product magnitudes from pushing softmax into tiny-gradient saturation regions",
                explanation=(
                    "For unit-variance components, the dot product Q·K has variance d_k. Dividing by sqrt(d_k) "
                    "restores unit variance so softmax stays in a well-conditioned gradient regime."
                ),
                difficulty=Difficulty.EASY,
                question_type=QuestionType.MULTIPLE_CHOICE,
                citation=c_sdpa,
            ),
            QuizQuestion(
                question=(
                    "True or False: A standard self-attention layer requires O(n) sequential operations "
                    "to connect all pairs of positions in a sequence of length n."
                ),
                answer="False",
                explanation=(
                    "Self-attention connects all positions in O(1) sequential operations. It is recurrent "
                    "layers (RNN/LSTM) that require O(n) sequential operations."
                ),
                difficulty=Difficulty.EASY,
                question_type=QuestionType.TRUE_FALSE,
                citation=c_why,
            ),
            QuizQuestion(
                question=(
                    "In the Transformer base model (d_model = 512, h = 8 heads), each head uses "
                    "key/value dimension d_k = d_v = ___, keeping total cost similar to single-head attention."
                ),
                answer="64",
                explanation="Because d_k = d_v = d_model / h = 512 / 8 = 64, total compute across 8 heads matches one 512-dim head.",
                difficulty=Difficulty.EASY,
                question_type=QuestionType.FILL_BLANK,
                citation=c_mha,
            ),
            QuizQuestion(
                question=(
                    "You are deploying a Transformer decoder for autoregressive code completion, and during "
                    "training your validation loss drops suspiciously near zero while test generation outputs garbage. "
                    "Which decoder safeguard was most likely omitted?"
                ),
                options=[
                    "A) Residual dropout on the encoder embeddings",
                    "B) Sinusoidal positional encodings on the output vocabulary",
                    "C) Look-ahead (causal) masking in the decoder self-attention sub-layer",
                    "D) Label smoothing on the cross-entropy loss",
                ],
                answer="C) Look-ahead (causal) masking in the decoder self-attention sub-layer",
                explanation=(
                    "Without causal masking, decoder position i attends directly to target tokens at positions > i "
                    "during teacher-forced training, leaking the answer and collapsing at inference time."
                ),
                difficulty=Difficulty.MEDIUM,
                question_type=QuestionType.SCENARIO,
                citation=c_mask,
            ),
            QuizQuestion(
                question=(
                    "Why does the Transformer inject positional encodings into input embeddings, "
                    "and what property makes sinusoidal encodings attractive?"
                ),
                answer=(
                    "Self-attention has no recurrence or convolution and is permutation-equivariant, so positional "
                    "encodings supply token order. Sinusoids allow any fixed offset PE(pos + k) to be expressed as "
                    "a linear function of PE(pos), helping heads attend to relative offsets."
                ),
                explanation="Without explicit position signals, shuffling input tokens yields identically shuffled attention outputs.",
                difficulty=Difficulty.MEDIUM,
                question_type=QuestionType.SHORT_ANSWER,
                citation=c_pos,
            ),
            QuizQuestion(
                question=(
                    "Compare Self-Attention vs. Recurrent layers in terms of per-layer complexity, "
                    "sequential operations, and maximum path length for long-range dependencies."
                ),
                answer=(
                    "Self-Attention has O(n^2·d) complexity, O(1) sequential operations, and O(1) max path length. "
                    "Recurrent layers have O(n·d^2) complexity, O(n) sequential operations, and O(n) max path length. "
                    "Self-Attention is faster when n < d and learns long-range dependencies more easily, whereas RNNs scale linearly in n."
                ),
                explanation=(
                    "Shorter maximum path length makes gradient flow across distant tokens far easier, "
                    "and O(1) sequential ops enables full sequence parallelism on GPUs."
                ),
                difficulty=Difficulty.HARD,
                question_type=QuestionType.COMPARISON,
                citation=c_why,
            ),
            QuizQuestion(
                question="How does the Transformer optimizer schedule adjust the learning rate during the first 4,000 steps?",
                options=[
                    "A) Cosine decay starting immediately from 1e-3",
                    "B) Linear warmup for 4,000 steps followed by inverse-square-root decay",
                    "C) Constant learning rate with SGD and momentum 0.9",
                    "D) Exponential doubling every 1,000 steps",
                ],
                answer="B) Linear warmup for 4,000 steps followed by inverse-square-root decay",
                explanation=(
                    "The paper uses Adam (beta1=0.9, beta2=0.98, eps=1e-9) with a linear warmup over "
                    "warmup_steps=4000 steps, then decays proportional to step^(-0.5)."
                ),
                difficulty=Difficulty.MEDIUM,
                question_type=QuestionType.MULTIPLE_CHOICE,
                citation=c_train,
            ),
            QuizQuestion(
                question=(
                    "True or False: In the Transformer encoder stack, each of the 6 layers wraps "
                    "both sub-layers with residual connections followed by layer normalization."
                ),
                answer="True",
                explanation=(
                    "Every encoder layer applies LayerNorm(x + Sublayer(x)) around both Multi-Head "
                    "Self-Attention and the Position-Wise Feed-Forward Network."
                ),
                difficulty=Difficulty.EASY,
                question_type=QuestionType.TRUE_FALSE,
                citation=c_arch,
            ),
        ],
        flashcards=[
            Flashcard(
                front="Write the Scaled Dot-Product Attention formula and explain the scaling factor.",
                back="Attention(Q, K, V) = softmax(Q K^T / sqrt(d_k)) V. Dividing by sqrt(d_k) keeps dot-product variance near 1 so softmax does not saturate with vanishing gradients.",
                tags=["attention", "math"],
                citation=c_sdpa,
            ),
            Flashcard(
                front="Why use Multi-Head Attention instead of a single full-width attention head?",
                back="Multiple heads let the model jointly attend to different representation subspaces at different positions—averaging inhibits this in a single head—at roughly identical total compute.",
                tags=["attention", "architecture"],
                citation=c_mha,
            ),
            Flashcard(
                front="What are the three attention mechanisms inside the original Transformer?",
                back="1) Encoder self-attention (bidirectional); 2) Masked decoder self-attention (causal); 3) Encoder–decoder cross-attention (Q from decoder, K & V from encoder).",
                tags=["architecture"],
                citation=c_mask,
            ),
            Flashcard(
                front="Compare max path length between any two positions: Self-Attention vs. RNN vs. CNN (kernel k).",
                back="Self-Attention: O(1) | RNN: O(n) | Dilated/stacked CNN: O(log_k(n)).",
                tags=["complexity"],
                citation=c_why,
            ),
            Flashcard(
                front="When is a Self-Attention layer computationally cheaper per layer than a Recurrent layer?",
                back="When sequence length n is smaller than representation dimension d (since O(n^2·d) < O(n·d^2) iff n < d).",
                tags=["complexity", "math"],
                citation=c_why,
            ),
            Flashcard(
                front="What optimizer hyperparameters and warmup schedule did Vaswani et al. (2017) use?",
                back="Adam with beta1=0.9, beta2=0.98, eps=1e-9; linear warmup for 4,000 steps then inverse square-root decay scaled by d_model^(-0.5).",
                tags=["training"],
                citation=c_train,
            ),
            Flashcard(
                front="Why are positional encodings necessary in a Transformer?",
                back="Because self-attention contains neither recurrence nor convolution and treats tokens as a set unless position vectors are added to embeddings.",
                tags=["architecture", "math"],
                citation=c_pos,
            ),
            Flashcard(
                front="What BLEU score did Transformer (big) achieve on WMT 2014 English-to-German?",
                back="28.4 BLEU—beating all previously published single models and ensembles at a fraction of the training cost.",
                tags=["results"],
                citation=c_results,
            ),
        ],
        practice_exercises=[
            PracticeExercise(
                title="Derive the Variance of Unscaled Dot-Product Logits",
                description=(
                    "Assume query q and key k in R^{d_k} have i.i.d. components with mean 0 and variance 1. "
                    "Prove that Var(q · k) = d_k and compute the exact scaling factor that normalizes variance to 1."
                ),
                difficulty=Difficulty.EASY,
                exercise_type="derivation",
                hints=[
                    "Write q · k as the sum over i = 1..d_k of q_i * k_i.",
                    "For independent zero-mean variables, Var(q_i * k_i) = E[q_i^2] * E[k_i^2] = 1.",
                ],
                solution=(
                    "Since q_i and k_i are independent with mean 0 and variance 1, E[q_i k_i] = 0 and "
                    "Var(q_i k_i) = E[q_i^2] E[k_i^2] = 1. Summing d_k independent terms gives "
                    "Var(q · k) = d_k, so standard deviation is sqrt(d_k). Dividing by sqrt(d_k) yields "
                    "Var((q · k) / sqrt(d_k)) = d_k / d_k = 1."
                ),
                citation=c_sdpa,
            ),
            PracticeExercise(
                title="Implement Multi-Head Attention with Causal Masking",
                description=(
                    "Write a PyTorch `MultiHeadAttention` module supporting `d_model = 512`, `h = 8` heads, "
                    "and an optional causal upper-triangular mask. Verify output shape matches `(batch, seq_len, d_model)`."
                ),
                difficulty=Difficulty.MEDIUM,
                exercise_type="implementation",
                hints=[
                    "Reshape `(B, T, d_model)` into `(B, h, T, d_k)` before computing `Q @ K^T / sqrt(d_k)`.",
                    "Apply `torch.tril(torch.ones(T, T))` as a mask filling zeros with `-inf` before softmax.",
                ],
                solution=(
                    "Project inputs via four linear layers `W_q, W_k, W_v, W_o` of shape `(d_model, d_model)`. "
                    "Split last dim into `(h, d_k)` and transpose to `(B, h, T, d_k)`, compute scaled dot-product "
                    "attention with `scores.masked_fill(mask == 0, float('-inf'))`, transpose back to `(B, T, h, d_k)`, "
                    "reshape to `(B, T, d_model)`, and apply `W_o`."
                ),
                citation=c_mha,
            ),
            PracticeExercise(
                title="Diagnose a Sequence-Length Bottleneck",
                description=(
                    "A team feeds 32,768-token log files into a standard `d_model = 512` Transformer and hits OOM. "
                    "Compute the attention score matrix size per layer for `batch = 4, h = 8` in fp16 and propose two architectural mitigations."
                ),
                difficulty=Difficulty.HARD,
                exercise_type="analysis",
                hints=[
                    "Attention score tensor shape is `(batch, heads, seq_len, seq_len)`.",
                    "Consider restricted local window attention from Section 4 or IO-aware tiling (FlashAttention).",
                ],
                solution=(
                    "Each layer's score tensor has `4 * 8 * 32768 * 32768 = 34.36 billion` elements; in fp16 "
                    "(2 bytes), that is **64 GiB per layer** for attention scores alone. Mitigations: "
                    "(1) Restricted local/sliding-window attention reducing memory to `O(r · n)` (Table 1 of the paper); "
                    "(2) FlashAttention tiled computation avoiding materializing the full `n x n` matrix in HBM."
                ),
                citation=c_why,
            ),
        ],
        metadata={
            "language": "en",
            "demo": True,
            "paper": "Vaswani et al., NeurIPS 2017 (arXiv:1706.03762)",
        },
    )


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    pack = build_transformer_demo_pack()
    audit = audit_pack(pack, strict=True)
    if not audit.ok:
        raise SystemExit(f"Demo pack failed strict audit: {audit.issues}")

    dest_dir = repo_root / "assets" / "live-demo"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_file = dest_dir / "index.html"

    with tempfile.TemporaryDirectory() as tmp:
        generated = WebExporter().export(pack, tmp)
        shutil.copy2(generated, dest_file)

    print(
        f"Built {dest_file} "
        f"({dest_file.stat().st_size:,} bytes; "
        f"citations={audit.metrics['cited_interactive_items']}/"
        f"{audit.metrics['interactive_items']}, "
        f"errors={audit.metrics['errors']}, warnings={audit.metrics['warnings']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
