<template>
  <div class="modal rmodal" :class="`pos${position}`" v-if="isVisible">
    <div class="modal-content">
      <h2>{{ title }}</h2>
      <RotateSquare2 class='spinner' v-if="isLoading" :size="'40px'" :background="'#ff5733'"></RotateSquare2>
      <p class="error" v-else-if="error">{{ error }}</p>
      <!-- an empty list is an answer, not a failure: saying so keeps the popup
           from looking like a popup that never loaded -->
      <p class="empty" v-else-if="items.length === 0">Nothing stored on this server</p>
      <ol v-else>
        <li v-for="(item, index) in items" :key="index"
          :class="{ 'odd-item': index % 2 !== 0, 'even-item': index % 2 === 0 }">
          <span class="entry-id">{{ entryId(item) }}</span>
          <span class="entry-note" v-if="entryNote(item)">{{ entryNote(item) }}</span>
        </li>
      </ol>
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
    // What the popup is about, so one component serves every stored-definition
    // list (ADL 2 templates, ADL 1.4 archetypes, ADL 2 archetypes).
    title: {
      type: String,
      required: true,
    },
    items: {
      type: Array,
      required: true,
    },
    // Reason the list could not be read, as the server told it: an empty
    // popup would leave the user guessing.
    error: {
      type: String,
      default: null,
    },
    // Which of the four staggered screen positions this list takes. The three
    // definition popups share this component, so the sidebar says which one
    // sits where; the cycle restarts after the four upper popups, and the
    // CSS clamp keeps every position fully on screen.
    position: {
      type: Number,
      default: 4,
    },
  },
  components: {
    RotateSquare2,
  },
  methods: {
    // The backend sends one entry per definition as "{id} # {note}" when there
    // is something to say besides the id (a template's concept); an archetype
    // is just its id, and then the note is left out.
    entryId(item) {
      return item.split(' # ')[0];
    },
    entryNote(item) {
      return item.split(' # ')[1] || '';
    },
    closeListModal() {
      this.$emit("close-list-modal");
    },
  },
};
</script>

<style scoped>
.error {
  color: #ffb3a7;
  margin: 10px 20px;
}

.empty {
  font-style: italic;
  margin: 10px 20px;
}

.entry-note {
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
