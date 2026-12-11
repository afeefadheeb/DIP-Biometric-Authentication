"""Explicit NumPy/OpenCV descriptors; no biometric recognition service."""
import cv2
import numpy as np


def unit(vector):
    vector = np.asarray(vector, dtype=np.float32)
    norm = np.linalg.norm(vector)
    if not np.isfinite(norm) or norm < 1e-8:
        raise ValueError("Insufficient texture to form a template.")
    return vector / norm


def uniform_lbp(gray):
    # Eight neighbours, clockwise; 58 uniform patterns plus one non-uniform bin.
    center = gray[1:-1, 1:-1]
    code = np.zeros_like(center, dtype=np.uint8)
    for bit, (dy, dx) in enumerate([(-1,-1),(-1,0),(-1,1),(0,1),(1,1),(1,0),(1,-1),(0,-1)]):
        neighbour = gray[1+dy:gray.shape[0]-1+dy, 1+dx:gray.shape[1]-1+dx]
        code |= ((neighbour >= center).astype(np.uint8) << bit)
    table = np.full(256, 58, dtype=np.uint8)
    index = 0
    for value in range(256):
        bits = [(value >> b) & 1 for b in range(8)]
        if sum(bits[b] != bits[(b+1) % 8] for b in range(8)) <= 2:
            table[value] = index
            index += 1
    mapped = table[code]
    histograms = []
    for row in np.array_split(mapped, 8, axis=0):
        for cell in np.array_split(row, 8, axis=1):
            hist = np.bincount(cell.ravel(), minlength=59).astype(np.float32)
            histograms.append(np.sqrt(hist / hist.sum()))
    return unit(np.concatenate(histograms)), mapped


def line_descriptor(gray):
    responses = []
    for angle in np.linspace(0, np.pi, 6, endpoint=False):
        kernel = np.zeros((13, 13), np.uint8)
        dx, dy = int(round(6*np.cos(angle))), int(round(6*np.sin(angle)))
        cv2.line(kernel, (6-dx, 6-dy), (6+dx, 6+dy), 1, 1)
        responses.append(cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel))
    creases = np.max(responses, axis=0).astype(np.uint8)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    magnitude, orientation = cv2.cartToPolar(gx, gy)
    weights = magnitude * (creases.astype(np.float32) / 255.0 + 0.05)
    bins = np.floor((orientation % np.pi) * 9 / np.pi).astype(int).clip(0, 8)
    vector = []
    for y in range(0, gray.shape[0], 24):
        for x in range(0, gray.shape[1], 24):
            hist = np.bincount(bins[y:y+24,x:x+24].ravel(),
                               weights=weights[y:y+24,x:x+24].ravel(), minlength=9)
            hist = hist / (np.linalg.norm(hist) + 1e-8)
            hist = np.minimum(hist, 0.2)
            vector.extend(hist / (np.linalg.norm(hist) + 1e-8))
    return unit(vector), creases


def extract(gray, mask=None):
    if mask is not None:
        gray = gray.copy()
        gray[mask == 0] = int(np.median(gray[mask > 0]))

    lines, line_image = line_descriptor(gray)
    lbp, lbp_image = uniform_lbp(gray)
    return {"lines": lines, "lbp": lbp}, {
        "Palm-line enhancement": line_image,
        "Local binary patterns": (lbp_image * (255/58)).astype(np.uint8)
    }


def aggregate(samples):
    if len(samples) < 3:
        raise ValueError("At least three valid, distinct enrollment images are required.")
    return {method: unit(np.mean([s[method] for s in samples], axis=0)) for method in ("lines", "lbp")}


def compare(sample, template, line_weight=0.5):
    scores = {method: float(np.clip(np.dot(sample[method], template[method]), 0, 1)) for method in ("lines", "lbp")}
    scores["fusion"] = line_weight*scores["lines"] + (1-line_weight)*scores["lbp"]
    return scores
