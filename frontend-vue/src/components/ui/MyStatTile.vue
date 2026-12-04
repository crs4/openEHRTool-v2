<template>
  <div class="stat-tile">
    <span class="stat-label">{{ label }}</span>
    <span class="stat-value" :title="hint">{{ display }}</span>
    <span class="stat-sub" v-if="sub">{{ sub }}</span>
    <span class="stat-sub stat-warn" v-else-if="unavailable">{{ hint }}</span>
    <div class="stat-bar" v-if="ratio !== null">
      <div class="stat-bar-fill" :style="{ width: barWidth }"></div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'MyStatTile',
  props: {
    label: {
      type: String,
      default: '',
    },
    // the number the dashboard reports, or the string "Unavailable"
    value: {
      type: [Number, String],
      default: '',
    },
    // the smaller line under the number, e.g. "2 in use / 6 empty"
    sub: {
      type: String,
      default: '',
    },
    // 0..1 share drawn as the thin bar, null hides the bar
    ratio: {
      type: Number,
      default: null,
    },
  },
  computed: {
    unavailable() {
      return this.value === 'Unavailable' || this.value === '' || this.value === null;
    },
    display() {
      return this.unavailable ? '—' : this.value;
    },
    hint() {
      return this.unavailable ? 'The server did not answer this count' : '';
    },
    barWidth() {
      if (this.ratio === null || Number.isNaN(this.ratio)) {
        return '0%';
      }
      return `${Math.round(Math.min(Math.max(this.ratio, 0), 1) * 100)}%`;
    },
  },
};
</script>

<style scoped>
.stat-tile {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 16px;
  background-color: #fff;
  border: 1px solid #e3e3e3;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
}

.stat-label {
  font-size: 12px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: #5e5d5d;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.1;
  color: #1e5696;
}

.stat-sub {
  font-size: 12px;
  color: #5e5d5d;
}

.stat-warn {
  color: #a94442;
}

.stat-bar {
  height: 5px;
  border-radius: 3px;
  background-color: #ececec;
  overflow: hidden;
}

.stat-bar-fill {
  height: 100%;
  border-radius: 3px;
  background-color: #bad489;
}
</style>
