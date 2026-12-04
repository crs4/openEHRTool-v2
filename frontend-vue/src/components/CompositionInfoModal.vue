<template>
  <div class="modal rmodal pos3 w-composition" v-if="isVisible">
    <div class="modal-content">
      <h2>Stored Compositions:</h2>
      <h3>CompositionVid # EHRid</h3>
      <RotateSquare2 class='spinner' v-if="isLoading" :size="'40px'" :background="'#ff5733'"></RotateSquare2>
      <ol>
        <li v-for="(composition, index) in compositionData" :key="composition"
          :class="{ 'odd-item': index % 2 !== 0, 'even-item': index % 2 === 0 }">
          {{ composition }}
        </li>
      </ol>

      <!-- <div class="buttons">
        <button @click="closeCompositionModal">Close</button>
      </div> -->
    </div>
  </div>
</template>

<script>
import RotateSquare2 from '@/components/ui/RotateSquare2.vue';
import './modal-layout.css';
export default {
  props: {
    isVisible: {
      type: Boolean,
      required: true,
    },
    isLoading: {
      type: Boolean,
      required: true,
    },
    compositionData: {
      type: Array,
      required: true,
    },
  },
  components: {
    RotateSquare2,
  },
  methods: {
    closeCompositionModal() {
      this.$emit("close-composition-modal");
    },
  },
};
</script>

<style scoped>
.buttons {
  display: flex;
  margin-top: 20px;
}

button {
  padding: 10px 20px;
  font-size: 1rem;
  cursor: pointer;
}

button:hover {
  background-color: #ccc;
}

.even-item {
  background-color: #5e5d5d;
  ;
  /* Light grey for even items */
}

/* Style for odd items */
.odd-item {
  background-color: #912929;
  /* Slightly darker grey for odd items */
}

.spinner {
  margin-top: 20px;
  margin-bottom: 20px;
  margin-left: 60px;
  margin-right: 20px;
  padding: 20px;
}
</style>
