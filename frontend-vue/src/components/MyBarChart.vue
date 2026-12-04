<template>
  <div class="chart-wrap">
    <Bar :data="chartData" :options="chartOptions" />
  </div>
</template>

<script>
import { defineComponent } from 'vue';
import { Bar } from 'vue-chartjs';
import { Chart as ChartJS, Title, Tooltip, Legend, BarElement, CategoryScale, LinearScale } from 'chart.js';

// Register the necessary chart.js components
ChartJS.register(Title, Tooltip, Legend, BarElement, CategoryScale, LinearScale);

export default defineComponent({
  name: 'MyBarChart',
  components: {
    Bar,
  },
  props: {
    data: Object, // Accept the data as a prop
    // a horizontal bar reads better when the labels are ids or long names
    horizontal: {
      type: Boolean,
      default: false,
    },
  },
  computed: {
    chartData() {
      return this.data || {}; // Return the data passed as a prop
    },
    chartOptions() {
      return {
        responsive: true,
        // the card gives the height: without this the canvas grows past it
        maintainAspectRatio: false,
        indexAxis: this.horizontal ? 'y' : 'x',
        plugins: {
          legend: {
            display: false,
          },
          tooltip: {
            enabled: true,
            mode: 'index',
            callbacks: {
              label: function (tooltipItem) {
                return tooltipItem.label + ': ' + tooltipItem.formattedValue;
              },
            },
          },
        },
        scales: this.horizontal
          ? {
            x: { beginAtZero: true, ticks: { precision: 0 } },
            y: { ticks: { autoSkip: false } },
          }
          : {
            x: { beginAtZero: true },
            y: { beginAtZero: true, ticks: { precision: 0 } },
          },
      };
    },
  },
});
</script>

<style scoped>
.chart-wrap {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 0;
}
</style>
