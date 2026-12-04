<template>
  <div class="modal" :class="`pos${position}`" v-if="isVisible">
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
.modal {
  /* Same as the party popup: the page's method zone (z-index 10) and main
     content (z-index 0) come after this popup in the DOM and would swallow
     every mouse press on it, so the popup must sit above both to be usable. */
  z-index: 20;
  --m-w: 500px;
  --m-h: 300px;
  /* Which of the four staggered positions this list takes comes from the
     sidebar, since the three definition popups share this component; the row
     of the layout follows from it, in the pos classes below. */
  --m-row: 0;
  /* The strip on the right edge, where the icons that open and close these
     popups live: a popup never covers them, however narrow the window, so a
     popup can always be closed again. */
  --m-strip: 60px;
  /* Space left for the box once the sidebar strip is taken away. The stagger
     offsets are scaled down to fit in it, rather than clamped: clamping would
     collapse two popups onto the very same spot, hiding one of them. */
  --m-room-x: calc(100% - var(--m-strip) - 10px);
  --m-room-y: calc(100% - 10px);
  --m-fit-x: max(0, min(1, (var(--m-room-x) - var(--m-w)) / 590px));
  --m-fit-y: max(0, min(1, (var(--m-room-y) - var(--m-h)) / 300px));
  --m-right-used: max(var(--m-strip), calc(var(--m-right) * var(--m-fit-x)));
  --m-box-w: min(var(--m-w), calc(var(--m-room-x) - var(--m-right-used) + var(--m-strip)));
  --m-top-used: calc(var(--m-top) * var(--m-fit-y));
  /* The box height: never taller than the room below it, and for a popup of
     the upper row never taller than the point where the lower row begins, so
     two popups stacked one above the other never cover each other. */
  --m-box-h: min(var(--m-h),
    calc(var(--m-room-y) - var(--m-top-used) - 5px),
    calc((1 - var(--m-row)) * 300px * var(--m-fit-y) + var(--m-row) * 9999px));
  /* 100%, not 100vw: a fixed box is measured against the part of the window
     the page can be placed in, which leaves out the scrollbar. The size is set
     here rather than on the content, so that the percentages have something
     definite to resolve against. */
  position: fixed;
  top: var(--m-top-used);
  right: var(--m-right-used);
  width: var(--m-box-w);
  height: var(--m-box-h);
  display: flex;
  justify-content: center;
  align-items: center;
  border-radius: 10px;
  background-color: rgba(0, 0, 0, 0.5);
}

/* The four staggered positions, the same the upper popups use. */
.modal.pos1 {
  --m-top: 0px;
  --m-right: 50px;
}

.modal.pos2 {
  --m-top: 0px;
  --m-right: 440px;
}

.modal.pos3 {
  --m-row: 1;
  --m-top: 300px;
  --m-right: 50px;
}

.modal.pos4 {
  --m-row: 1;
  --m-top: 300px;
  --m-right: 590px;
}

.modal-content {
  background-color: #5e5d5d;
  color: white;
  border-radius: 10px;
  width: 100%;
  height: 100%;
  overflow-y: scroll;
  text-align: center;
}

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
