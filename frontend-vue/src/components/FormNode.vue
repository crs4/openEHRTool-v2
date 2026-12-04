<template>
  <div class="form-node">
    <div class="form-node-header">
      <span class="form-node-name">{{ node.name }}</span>
      <span class="form-node-meta">{{ node.rm_type }} &middot; {{ cardinality }}</span>
      <!-- A repeatable node gets one pair of buttons: "+" adds an occurrence,
           "-" drops the last one together with its values. Renumbering a
           middle occurrence would silently move its data to another key. -->
      <span class="form-node-occurrences" v-if="node.repeatable && !isRoot">
        <button type="button" class="occurrence-button" @click="addOccurrence"
          title="Add an occurrence">+</button>
        <button type="button" class="occurrence-button" @click="removeOccurrence" :disabled="count === 0"
          title="Remove the last occurrence">&minus;</button>
      </span>
    </div>

    <div v-for="index in count" :key="index" class="form-occurrence">
      <p class="occurrence-label" v-if="node.repeatable && !isRoot">occurrence {{ index - 1 }}</p>

      <div class="form-field" v-for="field in node.fields" :key="keyOf(index - 1, field)">
        <label :class="{ 'field-required': field.required }" :title="fieldTitle(index - 1, field)">
          {{ field.name }}<span v-if="field.required" class="required-mark"> *</span>
        </label>
        <select v-if="hasOptions(field)" v-model="values[keyOf(index - 1, field)]">
          <option value="">-</option>
          <option v-for="option in field.options" :key="option.value" :value="option.value">
            {{ optionLabel(option) }}
          </option>
        </select>
        <input v-else :type="inputType(field)" :placeholder="placeholderFor(field)"
          v-model="values[keyOf(index - 1, field)]" />
      </div>

      <FormNode v-for="child in node.children" :key="countKey(ownPath(index - 1), child)" :node="child"
        :path="child.path" :parent-path="ownPath(index - 1)" />
    </div>
  </div>
</template>

<script>
// One node of a generated form: its fields, its child nodes, and for a
// repeatable node the buttons that add or drop an occurrence.
//
// The values typed into the form and the occurrence counters are not props:
// they belong to the page, which owns the flat composition it previews and
// posts. The page provides those two objects once and only ever changes their
// contents, so every node of the tree writes into, and reads back, the same
// state, and the preview shows exactly what gets posted.
//
// `path` is the node's own path, as the backend built the field keys from it.
// `parentPath` is the indexed path of the parent occurrence this node belongs
// to, and is null only for the composition root, which always occurs once.
import { defineComponent } from 'vue';
import { childPath, countKey, fieldKey, occurrences, dropOccurrence } from '@/formspec';

export default defineComponent({
  name: 'FormNode',
  props: {
    node: {
      type: Object,
      required: true,
    },
    path: {
      type: String,
      required: true,
    },
    parentPath: {
      type: String,
      default: null,
    },
  },
  inject: ['formValues', 'formCounts'],
  computed: {
    values() {
      return this.formValues;
    },
    counts() {
      return this.formCounts;
    },
    isRoot() {
      return this.parentPath === null;
    },
    count() {
      if (this.isRoot) {
        return 1;
      }
      return occurrences(this.parentPath, this.node, this.counts);
    },
    cardinality() {
      const maximum = this.node.max === -1 ? '*' : this.node.max;
      return `${this.node.min}..${maximum}`;
    },
  },
  methods: {
    childPath,
    countKey,
    ownPath(index) {
      if (this.isRoot) {
        return this.path;
      }
      return childPath(this.parentPath, this.node, index);
    },
    keyOf(index, field) {
      return fieldKey(this.ownPath(index), field);
    },
    // The flat key the field writes, plus where a dropdown came from when the
    // list is the openEHR common terminology and not the template's own.
    fieldTitle(index, field) {
      const key = this.keyOf(index - 1, field);
      return field.terminology ? `${key} · ${field.terminology}` : key;
    },
    hasOptions(field) {
      return Array.isArray(field.options) && field.options.length > 0;
    },
    optionLabel(option) {
      if (!option.label || option.label === option.value) {
        return option.value;
      }
      return `${option.value} - ${option.label}`;
    },
    inputType(field) {
      if (field.type === 'DECIMAL' || field.type === 'INTEGER') {
        return 'number';
      }
      return 'text';
    },
    placeholderFor(field) {
      if (field.hint) {
        return field.hint;
      }
      switch (field.type) {
        case 'DATETIME':
          return '2022-02-03T04:05:06Z';
        case 'DATE':
          return '2022-02-03';
        case 'TIME':
          return '04:05:06';
        case 'DECIMAL':
        case 'INTEGER':
          return '0';
        default:
          return '';
      }
    },
    addOccurrence() {
      this.counts[countKey(this.parentPath, this.node)] = this.count + 1;
    },
    removeOccurrence() {
      if (this.count === 0) {
        return;
      }
      dropOccurrence(this.parentPath, this.node, this.count - 1, this.values, this.counts);
      this.counts[countKey(this.parentPath, this.node)] = this.count - 1;
    },
  },
});
</script>

<style scoped>
.form-node {
  margin-left: 10px;
  margin-top: 6px;
  border-left: 1px solid #6b6b6b;
  padding-left: 8px;
}

.form-node-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.form-node-name {
  font-weight: bold;
  font-size: 0.85em;
}

.form-node-meta {
  font-size: 0.7em;
  font-style: italic;
  color: #cfcfcf;
}

.form-node-occurrences {
  display: flex;
  gap: 4px;
}

.occurrence-button {
  min-width: 22px;
  padding: 0 6px;
  line-height: 1.2;
}

.form-occurrence {
  margin-top: 4px;
}

.occurrence-label {
  font-size: 0.7em;
  font-style: italic;
  color: #cfcfcf;
  margin: 2px 0;
}

.form-field {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 2px 0;
}

.form-field label {
  font-size: 0.75em;
  min-width: 220px;
  text-align: right;
}

.form-field input,
.form-field select {
  font-size: 0.75em;
  width: 240px;
}

.required-mark {
  color: #ff8f7a;
}
</style>
