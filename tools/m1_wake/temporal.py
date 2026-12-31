"""Tiny temporal residual network. All operations are per-window, with no lookahead."""
import numpy as np

HOP = 320
WIDTH = 512
STEPS = 64
SAMPLES = (STEPS - 1)*HOP + WIDTH
STRIDE = 4
FEATURES = 24
FFT = np.hanning(WIDTH).astype("f")
KNOTS = 700*(np.geomspace(1+100/700, 1+7000/700, FEATURES+2)-1)
F = np.fft.rfftfreq(WIDTH, 1/16000)[:, None]
MEL = np.maximum(0, np.minimum((F-KNOTS[:-2])/np.diff(KNOTS)[:-1],
                              (KNOTS[2:]-F)/np.diff(KNOTS)[1:])).astype("f")


def spectrum(audio):
    frames = np.lib.stride_tricks.sliding_window_view(audio, WIDTH)[::HOP]
    return (abs(np.fft.rfft(frames*FFT))**2).astype("f") @ MEL


def normalize(spec):
    # Estimate the background separately in each mel bin and utterance window.
    floor = np.partition(spec, 10, axis=1)[:, 10:11]
    eps = spec.max((1, 2), keepdims=True)*1e-5 + 1e-10
    s = np.log1p(spec/(floor+eps))
    return s / np.maximum(np.sqrt(np.mean(s*s, axis=-1, keepdims=True)), 1.0)


def weights(rng):
    result = []
    for a, b in ((72, 20), (60, 20), (60, 24), (72, 24), (16*24, 32), (32, 3)):
        result.extend([rng.normal(0, np.sqrt(1.4/a), (a, b)).astype("f"), np.zeros(b, "f")])
    return result


def network(x, p, rng=None):
    layers = []
    n = len(x)
    for i, stride in enumerate((2, 1, 2, 1)):
        a = np.pad(x, ((0, 0), (1, 1), (0, 0)))
        z = np.concatenate([a[:, j:j+x.shape[1]:stride] for j in range(3)], axis=2)
        out = z @ p[2*i] + p[2*i+1]
        if stride == 1:
            out += x
        layers.append((x.shape, z, out, stride))
        x = np.maximum(out, 0)
    flat = x.reshape(n, -1)
    h = np.maximum(0, flat @ p[8] + p[9])
    mask = 1 if rng is None else (rng.random(h.shape) >= .2).astype("f")*1.25
    probs = (h*mask) @ p[10] + p[11]
    probs = np.exp(probs - probs.max(1, keepdims=True))
    probs /= probs.sum(1, keepdims=True)
    return probs, (layers, flat, h, mask)


def backward(cache, p, d):
    layers, flat, h, mask = cache
    dh = (d @ p[10].T)*mask*(h > 0)
    grads = [flat.T @ dh, dh.sum(0), (h*mask).T @ d, d.sum(0)]
    dx = (dh @ p[8].T).reshape(layers[-1][2].shape)
    for i in reversed(range(4)):
        shape, z, out, stride = layers[i]
        dy = dx*(out > 0)
        dz = dy.reshape(-1, dy.shape[-1])
        grads[:0] = [z.reshape(-1, z.shape[-1]).T @ dz, dz.sum(0)]
        if i:
            da = (dz @ p[2*i].T).reshape(len(dy), dy.shape[1], 3, shape[2])
            pad = np.zeros((shape[0], shape[1]+2, shape[2]), "f")
            for j in range(3):
                pad[:, j:j+shape[1]:stride] += da[:, :, j]
            dx = pad[:, 1:-1]
            if stride == 1:
                dx += dy
    return grads


def train(x, y, seed=43331):
    rng = np.random.default_rng(seed)
    mu, sd = x.mean((0, 1)), np.maximum(x.std((0, 1)), .05)
    x -= mu
    x /= sd
    p = weights(rng)
    m, v = [[np.zeros_like(w) for w in p] for _ in range(2)]
    balance = len(y)/(len(set(y))*np.bincount(y))
    step = 0
    for epoch in range(32):
        idx = rng.permutation(len(y))
        correct = 0
        for j in range(0, len(y), 96):
            ids = idx[j:j+96]
            step += 1
            batch = x[ids]
            # Random frequency masking is shared over the time axis only.
            for row in batch:
                k = rng.integers(0, FEATURES-2)
                row[:, k:k+rng.integers(0, 4)] = 0
            prob, cache = network(batch, p, rng)
            correct += int((prob.argmax(1) == y[ids]).sum())
            prob[np.arange(len(ids)), y[ids]] -= 1
            prob *= (balance[y[ids]]/len(ids))[:, None]
            for k, g in enumerate(backward(cache, p, prob)):
                if not k % 2:
                    g += p[k]*.0002
                m[k] = .9*m[k] + .1*g
                v[k] = .999*v[k] + .001*g*g
                rate = .0015 if epoch < 22 else .00035
                p[k] -= rate*m[k]/(1-.9**step)/(np.sqrt(v[k]/(1-.999**step))+1e-8)
        if epoch % 5 == 0 or epoch == 31:
            print("epoch", epoch+1, "fit", correct, len(y), flush=True)
    return [mu, sd, *p]
