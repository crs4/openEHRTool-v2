<template>
  <div class="modal" v-if="isVisible">
    <div class="modal-content">
      <h2>Stored EHRs:</h2>
      <RotateSquare2 class='ehrspinner' v-if="isLoading" :size="'40px'" :background="'#ff5733'"></RotateSquare2>
      <ol>
        <li v-for="(ehr, index) in ehrData" :key="ehr"
          :class="{ 'odd-item': index % 2 !== 0, 'even-item': index % 2 === 0 }">
          {{ ehr }}
        </li>
      </ol>
      <!-- Add more user information as needed -->

      <!-- <div class="buttons">
        <button @click="closeEHRModal">Close</button>
      </div> -->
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
    ehrData: {
      type: Array,
      required: true,
    },
  },
  components: {
    RotateSquare2,
  },
  methods: {
    closeEHRModal() {
      this.$emit("close-ehr-modal");
    },
  },
};
</script>

<style scoped>
.modal {
  /* Each popup takes one of the four staggered positions the right sidebar's
     popups use in turn. On a small window the offsets and the box shrink
     together, so the popup stays fully on screen instead of being pushed out
     of view, the way a fixed 590px offset used to. */
  z-index: 20;
  --m-row: 0;
  --m-top: 0px;
  --m-right: 50px;
  --m-w: 400px;
  --m-h: 300px;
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
  background-color: #5e5d5d;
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

.buttons {
  display: flex;
  margin-top: 40px;
  margin-left: 60px;
  margin-right: 40px;
}

button {
  /* padding: 0px 20px; */
  /* margin: 10px 10px; */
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

.ehrspinner {
  margin-top: 20px;
  margin-bottom: 20px;
  margin-left: 60px;
  margin-right: 20px;
  padding: 20px;
}
</style>
