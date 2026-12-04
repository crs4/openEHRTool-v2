<template>
  <div class="modal rmodal pos2 w-template" v-if="isVisible">
    <div class="modal-content">
      <h2>Stored ADL 1.4 templates:</h2>
      <RotateSquare2 class='spinner' v-if="isLoading" :size="'40px'" :background="'#ff5733'"></RotateSquare2>
      <ul>
        <li v-for="(item, index) in templateData" :key="index"
          :class="{ 'odd-item': index % 2 !== 0, 'even-item': index % 2 === 0 }">
          {{ item.template_id }} {{ item.created_timestamp }} UTC
        </li>
      </ul>

      <!-- <div class="buttons">
        <button @click="closeTemplateModal">Close</button>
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
    templateData: {
      type: Array,
      required: true,
    },
  },
  components: {
    RotateSquare2,
  },
  methods: {
    closeTemplateModal() {
      this.$emit("close-template-modal");
    },
  },
};
</script>

<style scoped>
.buttons {
  display: flex;
  margin-top: 40px;
  margin-left: 60px;
  margin-right: 40px;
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
