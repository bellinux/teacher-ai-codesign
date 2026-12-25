"""Statistics used by analysis.ipynb. numpy + scipy only (no R, no pingouin)."""
import numpy as np
from scipy import stats, optimize
from scipy.special import expit

# ---------- simple tests and effect sizes ----------
def rbc_mwu(x, y):
    """Rank-biserial r = 2U/(nm) - 1, positive when x tends to be larger than y."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    r = stats.mannwhitneyu(x, y, alternative="two-sided")
    return r.statistic, r.pvalue, 2 * r.statistic / (len(x) * len(y)) - 1

def rbc_wilcoxon(x, y):
    """Matched rank-biserial (R+ - R-)/(R+ + R-), zero differences dropped; also the counts of + and -."""
    d = np.asarray(x, float) - np.asarray(y, float)
    d = d[d != 0]
    r = stats.rankdata(abs(d))
    return (r[d > 0].sum() - r[d < 0].sum()) / r.sum(), int((d > 0).sum()), int((d < 0).sum())

def cronbach(X):
    """Cronbach's alpha: do the items agree with each other? X: rows = people, columns = items."""
    X = np.asarray(X, float); k = X.shape[1]
    return k / (k - 1) * (1 - X.var(axis=0, ddof=1).sum() / X.sum(axis=1).var(ddof=1))

def tost_ind(x, y, bound, equal_var=None):
    """Independent-samples TOST: p, mean difference, 90% CI. Pooled variance by default (as pingouin.tost)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if equal_var is None: equal_var = True
    n, m = len(x), len(y); v, w = x.var(ddof=1), y.var(ddof=1)
    # standard error and degrees of freedom of the difference
    if equal_var:
        df = n + m - 2; se = np.sqrt(((n - 1) * v + (m - 1) * w) / df * (1 / n + 1 / m))
    else:
        se = np.sqrt(v / n + w / m); df = se**4 / ((v / n)**2 / (n - 1) + (w / m)**2 / (m - 1))
    d = x.mean() - y.mean()
    # two one-sided tests: is the difference above -bound, and below +bound? The larger p counts
    p = max(stats.t.sf((d + bound) / se, df), stats.t.cdf((d - bound) / se, df))
    h = stats.t.ppf(.95, df) * se          # half width of the 90% confidence interval
    return p, d, (d - h, d + h)

def kappa(a, b):
    """Cohen's kappa: agreement between two coders beyond chance. a, b: codes 0/1."""
    a, b = np.asarray(a, int), np.asarray(b, int)
    # po = observed agreement, pe = agreement expected by chance
    po = (a == b).mean(); pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return (po - pe) / (1 - pe)

def icc_two_way(M):
    """ICC(2,1) and ICC(2,k), absolute agreement. M: rows = objects, columns = raters."""
    M = np.asarray(M, float); n, k = M.shape; g = M.mean()
    # mean squares: between objects (msr), between raters (msc), residual (mse)
    msr = k * ((M.mean(1) - g)**2).sum() / (n - 1)
    msc = n * ((M.mean(0) - g)**2).sum() / (k - 1)
    mse = ((M - M.mean(1, keepdims=True) - M.mean(0) + g)**2).sum() / ((n - 1) * (k - 1))
    return (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n), (msr - mse) / (msr + (msc - mse) / n)

# ---------- cumulative link mixed model ----------
class CLMM:
    """Cumulative logit with crossed random effects, Laplace-approximated likelihood,
    as ordinal::clmm in R (nAGQ = 1).  P(Y <= k) = logit^-1(theta_k - X beta - sum_g u_g).
    groups: list of (codes 0..q-1, z); z = 1 for a random intercept, a covariate for a random slope."""
    def __init__(self, y, X, groups):
        # y: scores as categories 0..K-1; X: fixed effects; Z: one column for each rater and each activity
        self.y = np.unique(y, return_inverse=True)[1]; self.K = self.y.max() + 1
        self.X = np.asarray(X, float); self.n, self.p = self.X.shape
        cols, self.gidx = [], []
        for g, (codes, z) in enumerate(groups):
            codes = np.asarray(codes); q = codes.max() + 1
            Z = np.zeros((self.n, q)); Z[np.arange(self.n), codes] = z
            cols.append(Z); self.gidx += [g] * q
        self.Z = np.hstack(cols); self.gidx = np.array(self.gidx); self.G = len(groups)
        self.u = np.zeros(self.Z.shape[1])
    def unpack(self, par):
        # parameters -> thresholds (always increasing), fixed effects, standard deviations of the random effects
        t = np.concatenate([[par[0]], par[0] + np.cumsum(np.exp(par[1:self.K - 1]))])
        return t, par[self.K - 1:self.K - 1 + self.p], np.exp(par[self.K - 1 + self.p:])
    def _pieces(self, t, eta):
        # log-probability of each observed score, with its first and second derivative
        T = np.concatenate([[-np.inf], t, [np.inf]])
        Fu, Fl = expit(T[self.y + 1] - eta), expit(T[self.y] - eta)
        fu, fl = Fu * (1 - Fu), Fl * (1 - Fl)
        P = np.clip(Fu - Fl, 1e-300, None)
        d1 = -(fu - fl) / P                                   # d logP / d eta
        d2 = (fu * (1 - 2 * Fu) - fl * (1 - 2 * Fl)) / P - d1**2
        return np.log(P), d1, d2
    def nll(self, par):
        # negative log-likelihood. First the most likely random effects are found (Newton steps),
        # then the likelihood around them is approximated (Laplace)
        t, b, s = self.unpack(par); S = s[self.gidx]; ZS = self.Z * S; xb = self.X @ b
        u = self.u.copy()
        f = lambda u: self._pieces(t, xb + ZS @ u)[0].sum() - .5 * u @ u
        cur = f(u)
        if not np.isfinite(cur): u[:] = 0; cur = f(u)
        for _ in range(100):
            _, d1, d2 = self._pieces(t, xb + ZS @ u)
            g = ZS.T @ d1 - u; H = (ZS * -d2[:, None]).T @ ZS + np.eye(len(u))
            step = np.linalg.solve(H, g); a = 1.
            while f(u + a * step) < cur - 1e-12 and a > 1e-8: a /= 2
            u = u + a * step; cur = f(u)
            if abs(g).max() < 1e-9: break
        _, _, d2 = self._pieces(t, xb + ZS @ u)
        H = (ZS * -d2[:, None]).T @ ZS + np.eye(len(u))
        self.u = u
        return -(cur - .5 * np.linalg.slogdet(H)[1])
    def fit(self):
        # starting values: thresholds from the observed proportions, no fixed effects
        c = np.cumsum(np.bincount(self.y))[:-1] / self.n; t = np.log(c / (1 - c))
        x0 = np.concatenate([[t[0]], np.log(np.diff(t)), np.zeros(self.p), np.full(self.G, np.log(.8))])
        bd = [(None, None)] * (self.K - 1 + self.p) + [(-6, 3)] * self.G
        r = optimize.minimize(self.nll, x0, method="L-BFGS-B", bounds=bd, options=dict(maxiter=500, ftol=1e-13, gtol=1e-6))
        self.par, self.loglik, m = r.x, -r.fun, len(r.x)
        free = [i for i in range(m) if i < self.K - 1 + self.p or r.x[i] > -5.9]   # sd ~ 0: left out of the Hessian
        # standard errors: from the curvature of the likelihood at its maximum (numerical second derivatives)
        h = 1e-3; H = np.zeros((len(free),) * 2); E = np.eye(m) * h
        for i, a in enumerate(free):
            for j, b in enumerate(free[:i + 1]):
                H[i, j] = H[j, i] = (self.nll(r.x + E[a] + E[b]) - self.nll(r.x + E[a] - E[b]) - self.nll(r.x - E[a] + E[b]) + self.nll(r.x - E[a] - E[b])) / (4 * h * h)
        V = np.linalg.inv(H); k = self.K - 1
        self.theta, self.beta, self.sd = self.unpack(r.x)
        self.V = V[k:k + self.p, k:k + self.p]; self.se = np.sqrt(np.diag(self.V))
        return self
    def contrast(self, c):
        # comparison between conditions: odds ratio, 95% confidence interval and p-value (Wald test)
        c = np.asarray(c, float); e = c @ self.beta; se = np.sqrt(c @ self.V @ c)
        return dict(OR=np.exp(e), lo=np.exp(e - 1.959964 * se), hi=np.exp(e + 1.959964 * se), p=2 * stats.norm.sf(abs(e / se)))
