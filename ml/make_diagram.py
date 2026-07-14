import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(7.2, 9.2))
ax.set_xlim(0, 10); ax.set_ylim(0, 13); ax.axis('off')

ORIG = '#D6E4F0'   # original system (blue)
ML = '#FCE4C6'     # ML upgrade we added (orange)
EDGE = '#1f3a5f'

boxes = [
    # (y_center, text, color)
    (12.0, 'Sensors\nMQ-135 gas  |  DHT11 temperature + humidity', ORIG),
    (10.2, 'ESP32 firmware\nreads sensors every ~2s, publishes readings', ORIG),
    (8.4,  'Firebase Realtime Database\nreadings/air  (latest reading)', ORIG),
    (6.4,  'Cloud Function  (the ML upgrade)\n1) append to 24h history  2) scale with saved stats\n3) run int8 1D-CNN  4) forecast = last value + predicted change', ML),
    (4.4,  'Firebase Realtime Database\nreadings/forecast  (predicted value + will-exceed flag)', ML),
    (2.6,  'Flutter app\npredictive banner: "air will worsen soon - ventilate"', ML),
]

for y, text, color in boxes:
    box = FancyBboxPatch((1.0, y-0.62), 8.0, 1.24,
                         boxstyle='round,pad=0.08,rounding_size=0.15',
                         linewidth=1.5, edgecolor=EDGE, facecolor=color)
    ax.add_patch(box)
    ax.text(5.0, y, text, ha='center', va='center', fontsize=9.0, color='#102030')

# arrows between consecutive boxes
ys = [b[0] for b in boxes]
for top, bot in zip(ys[:-1], ys[1:]):
    ar = FancyArrowPatch((5.0, top-0.66), (5.0, bot+0.66),
                         arrowstyle='-|>', mutation_scale=16,
                         linewidth=1.6, color=EDGE)
    ax.add_patch(ar)

# title + legend
ax.text(5.0, 12.95, 'AirSense - Predictive Air Quality Pipeline',
        ha='center', va='center', fontsize=12.5, fontweight='bold', color=EDGE)
ax.add_patch(FancyBboxPatch((1.0, 0.7), 0.5, 0.4, boxstyle='round,pad=0.02', facecolor=ORIG, edgecolor=EDGE))
ax.text(1.7, 0.9, 'Original system', va='center', fontsize=8.5)
ax.add_patch(FancyBboxPatch((5.0, 0.7), 0.5, 0.4, boxstyle='round,pad=0.02', facecolor=ML, edgecolor=EDGE))
ax.text(5.7, 0.9, 'What we added (ML)', va='center', fontsize=8.5)

plt.tight_layout()
out = '/Users/vignesverniyer/airsense-ml/architecture.png'
plt.savefig(out, dpi=160, bbox_inches='tight')
print('SAVED', out)
