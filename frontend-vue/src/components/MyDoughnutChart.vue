<template>
  <div class="chart-wrap">
    <Doughnut :data="chartData" :options="chartOptions" />
  </div>
</template>

<script>
import { defineComponent } from 'vue';
import { Doughnut } from 'vue-chartjs';
import { Chart as ChartJS, Title, Tooltip, Legend, ArcElement } from 'chart.js';

// Register the necessary chart.js components
ChartJS.register(Title, Tooltip, Legend, ArcElement);

export default defineComponent({
  name: 'MyDoughnutChart',
  components: {
    Doughnut,
  },
  props: {
    data: Object, // Accept the data as a prop
    // the number drawn in the middle of the ring
    centerLabel: {
      type: String,
      default: '',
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
        cutout: '62%',
        layout: {
          padding: 4,
        },
        plugins: {
          legend: {
            position: 'bottom',
            labels: {
              boxWidth: 12,
              font: { size: 11 },
            },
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
