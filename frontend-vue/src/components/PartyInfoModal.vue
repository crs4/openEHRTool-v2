<template>
  <div class="modal" v-if="isVisible">
    <div class="modal-content">
      <h2>Demographic parties:</h2>
      <RotateSquare2 class='spinner' v-if="isLoading" :size="'40px'" :background="'#ff5733'"></RotateSquare2>
      <p class="error" v-else-if="error">{{ error }}</p>
      <ol>
        <li v-for="(item, index) in partyData" :key="index"
          :class="{ 'odd-item': index % 2 !== 0, 'even-item': index % 2 === 0 }">
          <span class="party-id">{{ partyId(item) }}</span>
          <span class="party-type">{{ partyType(item) }}</span>
        </li>
      </ol>
    </div>
  </div>
</template>

<script>
import RotateSquare2 from '@/components/ui/RotateSquare2.vue';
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
    partyData: {
      type: Array,
      required: true,
    },
    // Reason the list could not be read, as the server told it: an empty
    // popup would leave the user guessing.
    error: {
      type: String,
      default: null,
    },
  },
  components: {
    RotateSquare2,
  },
  methods: {
    // The backend sends one entry per party as "{id} # {type}", the same shape
    // the composition list uses, so the type is shown apart from the id.
    partyId(item) {
      return item.split(' # ')[0];
    },
    partyType(item) {
      return item.split(' # ')[1] || '';
    },
    closePartyModal() {
      this.$emit("close-party-modal");
    },
  },
};
</script>

<style scoped>
.modal {
  position: fixed;
  top: 300px;
  right: 590px;
  display: flex;
  justify-content: center;
  align-items: center;
  border-radius: 10px;
  background-color: rgba(0, 0, 0, 0.5);
}

.modal-content {
  background-color: #5e5d5d;
  color: white;
  border-radius: 10px;
  width: 500px;
  max-width: 100%;
  height: 300px;
  max-height: 100%;
  overflow-y: scroll;
  text-align: center;
}

.error {
  color: #ffb3a7;
  margin: 10px 20px;
}

.party-type {
  font-style: italic;
  margin-left: 8px;
}

.even-item {
  background-color: #5e5d5d;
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
