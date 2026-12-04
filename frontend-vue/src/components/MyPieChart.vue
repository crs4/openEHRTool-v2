<template>
  <div class="chart-wrap">
    <Pie :data="chartData" :options="chartOptions" />
  </div>
</template>

<script>
import { defineComponent } from 'vue';
import { Pie } from 'vue-chartjs';
import { Chart as ChartJS, Title, Tooltip, Legend, ArcElement } from 'chart.js';

// Register the necessary chart.js components
ChartJS.register(Title, Tooltip, Legend, ArcElement);

export default defineComponent({
  name: 'MyPieChart',
  components: {
    Pie,
  },
  props: {
    data: Object, // Accept the data as a prop
    // where the legend sits: the dashboard cards are wide, so bottom fits better
    legendPosition: {
      type: String,
      default: 'bottom',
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
        layout: {
          padding: 4,
        },
        plugins: {
          legend: {
            position: this.legendPosition,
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
                return tooltipItem.label + ': ' + tooltipItem.formattedValue + '%';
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
