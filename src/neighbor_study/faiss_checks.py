"""Optional FAISS comparisons; never silently substitute a GPU or metric."""

from contextlib import contextmanager
from time import perf_counter_ns

import numpy as np


def load_faiss():
    try:
        import faiss
    except ImportError:
        return None
    return faiss


def capabilities(faiss):
    if faiss is None:
        return {"available": False, "reason": "FAISS is not installed"}
    return {
        "available": True, "version": getattr(faiss, "__version__", "unknown"),
        "compile_options": str(faiss.get_compile_options()),
        "blas_threshold": int(faiss.cvar.distance_compute_blas_threshold),
        "gpu_count": int(faiss.get_num_gpus()) if hasattr(faiss, "get_num_gpus") else 0,
        "installed_source_commit": "unknown; a nearby checkout does not identify the installed binary",
        "gpu_experiments": "not run; this runner measures CPU search only",
    }


@contextmanager
def cpu_settings(faiss, threshold):
    old_threads = faiss.omp_get_max_threads()
    old_threshold = faiss.cvar.distance_compute_blas_threshold
    try:
        faiss.omp_set_num_threads(1)
        faiss.cvar.distance_compute_blas_threshold = threshold
        yield
    finally:
        faiss.cvar.distance_compute_blas_threshold = old_threshold
        faiss.omp_set_num_threads(old_threads)


def float_search(faiss, queries, database, threshold, repeats):
    """Return all distances by candidate ID, but retain FAISS's chosen top ID.

    Timings are search-only, sorted all-neighbor retrieval (k=database size).
    That workload differs from the NumPy unsorted distance matrix calculation.
    """
    if queries.dtype != np.float32 or database.dtype != np.float32:
        raise ValueError("FAISS flat search comparison requires explicit float32 inputs")
    with cpu_settings(faiss, threshold):
        index = faiss.IndexFlatL2(database.shape[1])
        index.add(np.ascontiguousarray(database))
        q = np.ascontiguousarray(queries)
        index.search(q, len(database))
        times = []
        for _ in range(repeats):
            start = perf_counter_ns()
            distances, labels = index.search(q, len(database))
            times.append(perf_counter_ns() - start)
        expected = np.arange(len(database))
        if not all(np.array_equal(np.sort(row), expected) for row in labels):
            raise RuntimeError("FAISS did not return each database candidate exactly once")
        matrix = np.empty_like(distances)
        np.put_along_axis(matrix, labels, distances, axis=1)
    return matrix, labels[:, 0], times


def hamming_reference(queries, database):
    if queries.dtype != np.uint8 or database.dtype != np.uint8:
        raise ValueError("Hamming inputs must be packed uint8 bytes")
    if queries.ndim != 2 or database.ndim != 2 or queries.shape[1] != database.shape[1]:
        raise ValueError("Packed Hamming matrices must have equal code length")
    # Python int.bit_count is independent of FAISS's Hamming distance kernels.
    return np.array([[sum((int(a) ^ int(b)).bit_count() for a, b in zip(q, d))
                      for d in database] for q in queries], dtype=np.int32)


def hamming_check(faiss, bits, seed, n_database, n_queries, repeats):
    if bits < 8 or bits % 8:
        raise ValueError("Code length must be a positive multiple of eight")
    rng = np.random.default_rng(seed)
    database = rng.integers(0, 256, (n_database, bits // 8), dtype=np.uint8)
    queries = rng.integers(0, 256, (n_queries, bits // 8), dtype=np.uint8)
    database[1] = database[0]
    queries[0] = database[0]  # Deliberate zero-distance duplicate tie.
    reference = hamming_reference(queries, database)
    rows, arrays, times = [], {"queries": queries, "database": database, "reference": reference}, []
    if faiss is None:
        return [], arrays, times
    with cpu_settings(faiss, int(faiss.cvar.distance_compute_blas_threshold)):
        index = faiss.IndexBinaryFlat(bits)
        index.add(database)
        index.search(queries, n_database)
        for _ in range(repeats):
            start = perf_counter_ns()
            distances, labels = index.search(queries, n_database)
            times.append(perf_counter_ns() - start)
        if not all(np.array_equal(np.sort(row), np.arange(n_database)) for row in labels):
            raise RuntimeError("Binary search did not return each candidate exactly once")
        matrix = np.empty_like(distances)
        np.put_along_axis(matrix, labels, distances, axis=1)
    arrays.update(faiss_distances=matrix, faiss_labels=labels)
    for i in range(n_queries):
        minimum = reference[i].min()
        rows.append({"bits": bits, "seed": seed, "query": i,
                     "exact_distance_agreement": bool(np.array_equal(matrix[i], reference[i])),
                     "correct_nearest": bool(reference[i, labels[i, 0]] == minimum),
                     "tie_count": int(np.sum(reference[i] == minimum))})
    return rows, arrays, times
