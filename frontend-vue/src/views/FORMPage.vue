<template>
  <div id="app">
    <!-- You can have a global navbar, footer, or other common layout elements here -->
    <Sidebar @open-user-info="openUserInfo" />
    <rsidebar @open-ehr-info="openEHRInfo" @open-template-info="openTemplateInfo"
      @open-composition-info="openCompositionInfo" @open-aql-info="openAQLInfo"
      :ehr-open="isEHRInfoVisible" :template-open="isTemplateInfoVisible"
      :composition-open="isCompositionInfoVisible" :aql-open="isAQLInfoVisible" />
    <UserInfoModal v-if="isUserInfoVisible" :isVisible="isUserInfoVisible" :user="user" @close-modal="closeModal"
      @logout="logout" />

    <div class="method-selection-zone">
      <h3><i>Form Methods</i></h3>
      <div class="radio-group-container">
        <div class="radio-group">
          <label>
            <input type="radio" v-model="methodType" value="All" />
            All
          </label>
        </div>
        <div class="radio-group">
          <label>
            <input type="radio" v-model="methodType" value="Post" />
            Post
          </label>
          <label>
            <input type="radio" v-model="methodType" value="Put" />
            Put
          </label>
          <label>
            <input type="radio" v-model="methodType" value="Run" />
            Run
          </label>
          <label>
            <input type="radio" v-model="methodType" value="Del" />
            Del
          </label>
        </div>
      </div>

      <div v-for="(method, index) in filteredMethods" :key="index" class="method-item" :style="getMethodStyle(index)">
        <button @click="selectMethod(index)">{{ method.label }}</button>
      </div>
    </div>

    <div class="main-content">
      <!-- A form is generated from the template's WebTemplate and posted in
           the flat representation. Both platforms serve the WebTemplate the
           same way and both accept the same flat keys, so the page works
           unchanged on an EHRbase session and on a FerroEHR one. -->
      <div v-if="selectedMethod !== null" class="actions">
        <div class="method-title">
          <h2>{{ filteredMethods[selectedMethod].label }}</h2>
        </div>

        <!-- Parameter Form Zone -->
        <div class="input-section">
          <div class="parameters-title">
            <h3>Input</h3>
          </div>
          <div class="parameter-container">
            <div class="parameter-form">
              <div class="form-group" v-if="mode === 'create'">
                <label>Template:</label>
                <select v-model="selectedTemplate">
                  <option value="">-</option>
                  <option v-for="template in templates" :key="template" :value="template">{{ template }}</option>
                </select>
                <button @click="generateForm" :disabled="!selectedTemplate || isLoading">Generate form</button>
              </div>

              <template v-else-if="mode === 'update'">
                <div class="form-group">
                  <label>Saved form:</label>
                  <select v-model="selectedForm">
                    <option value="">-</option>
                    <option v-for="saved in savedForms" :key="saved.template_id" :value="saved.template_id">
                      {{ saved.template_id }}{{ missingTemplateMark(saved) }}
                    </option>
                  </select>
                  <button @click="regenerateForm"
                    :disabled="!selectedForm || isLoading || templateMissing">Update form</button>
                </div>
                <p class="form-warning" v-if="templateMissing">{{ missingTemplateNote }}</p>
              </template>

              <template v-else-if="mode === 'run'">
                <div class="form-group">
                  <label>Saved form:</label>
                  <select v-model="selectedForm">
                    <option value="">-</option>
                    <option v-for="saved in savedForms" :key="saved.template_id" :value="saved.template_id">
                      {{ saved.template_id }}{{ missingTemplateMark(saved) }}
                    </option>
                  </select>
                  <button @click="loadForm" :disabled="!selectedForm || isLoading || templateMissing">Get form</button>
                </div>
                <p class="form-warning" v-if="templateMissing">{{ missingTemplateNote }}</p>
              </template>

              <div class="form-group" v-else-if="mode === 'delete'">
                <label>Saved form:</label>
                <select v-model="selectedForm">
                  <option value="">-</option>
                  <option v-for="saved in savedForms" :key="saved.template_id" :value="saved.template_id">
                    {{ saved.template_id }}
                  </option>
                </select>
                <button @click="deleteForm" :disabled="!selectedForm || isLoading">Delete form</button>
              </div>

              <div class="form-group" v-if="form">
                <label>EHRid:</label>
                <input v-model="ehrid" placeholder="01a237f2-c14f-75a3-b0ee-927a2bca995a" />
              </div>

              <p class="form-note" v-if="form">
                One form per template: {{ form.template_id }}.json holds this field tree and its values
                under <code>forms/</code>.
              </p>
            </div>
          </div>
        </div>

        <!-- The generated form: one field per template element, with a "+" for
             every repeatable element or group, and the flat composition the
             fields currently describe. -->
        <div class="form-editor" v-if="form">
          <div class="form-editor-header">
            <h3>
              {{ form.template_id }}
              <span class="form-version">template version {{ form.template_version || 'unknown' }}</span>
            </h3>
            <div class="action-group">
              <div class="action-button">
                <button @click="saveForm" :disabled="isLoading">save form</button>
              </div>
              <div class="action-button">
                <button @click="insertComposition" :disabled="isLoading">insert composition</button>
              </div>
            </div>
          </div>

          <p class="form-warning" v-if="missing.length">
            Required elements still empty: {{ missing.join(', ') }}
          </p>
          <p class="form-warning" v-if="conflicts.length">
            A code and its free text &quot;other&quot; cannot be sent together:
            {{ conflicts.join(', ') }}
          </p>

          <FormNode :node="form.root" :path="form.root.path" :parent-path="null" :values="values"
            :counts="counts" />

          <div class="form-payload">
            <h4>Flat composition</h4>
            <pre>{{ payloadText }}</pre>
          </div>
        </div>

        <!-- Separator Line between Top and Results -->
        <div class="separator"></div>

        <!-- Results Section -->
        <div class="results-section">
          <h3>Results</h3>
          <div class="results-container">
            <div class="results-content">
              <div v-if="resultsOK" class="flex justify-center items-center">
                <button type="submit" @click="saveResultsToFile">Save Results to File</button>
              </div>
              <pre>{{ results }}</pre>
            </div>
            <div v-if="isLoading" class="flex justify-center items-center ehr-spinner">
              <Circle4Spinner :size="'50px'" :background="'#48f791'"></Circle4Spinner>
            </div>
          </div>
        </div>
      </div>
      <div v-else class="no-method">
        <p>Please select a method from the left methods menu.</p>
      </div>
    </div>

    <EHRInfoModal v-if="isEHRInfoVisible" :isVisible="isEHRInfoVisible" :ehrData="ehrData"
      @close-ehr-modal="closeEHRInfo" :isLoading="isLoadingEHR" />
    <TemplateInfoModal v-if="isTemplateInfoVisible" :isVisible="isTemplateInfoVisible" :templateData="templateData"
      @close-template-modal="closeTemplateInfo" :isLoading="isLoadingTemplate" />
    <CompositionInfoModal v-if="isCompositionInfoVisible" :isVisible="isCompositionInfoVisible"
      :compositionData="compositionData" @close-composition-modal="closeCompositionInfo"
      :isLoading="isLoadingComposition" />
    <AQLInfoModal v-if="isAQLInfoVisible" :isVisible="isAQLInfoVisible" :aqlData="aqlData"
      @close-aql-modal="closeAQLInfo" :isLoading="isLoadingAQL" />
  </div>
</template>

<script>
import Sidebar from '@/components/LeftSidebar.vue';
import UserInfoModal from '@/components/UserInfoModal.vue';
import rsidebar from '@/components/RightSidebar.vue';
import EHRInfoModal from '@/components/EHRInfoModal.vue';
import TemplateInfoModal from '@/components/TemplateInfoModal.vue';
import CompositionInfoModal from '@/components/CompositionInfoModal.vue';
import AQLInfoModal from '@/components/AQLInfoModal.vue';
import FormNode from '@/components/FormNode.vue';
import { defineComponent } from "vue";
import axios from 'axios';
import Circle4Spinner from '@/components/ui/Circle4Spinner.vue';
import { BACKEND_HOST } from '@/config';
import { clearAuth, authHeaders } from '@/auth';
import { buildFlatPayload, missingRequired, conflictingFields } from '@/formspec';
import { applyTerminology } from '@/terminology';

export default defineComponent({
  name: 'FORMPage',
  components: {
    Sidebar,
    UserInfoModal,
    rsidebar,
    EHRInfoModal,
    TemplateInfoModal,
    CompositionInfoModal,
    AQLInfoModal,
    FormNode,
    Circle4Spinner,
  },
  data() {
    return {
      resultsName: 'form.json',
      methodType: "All",
      resultsOK: false,
      isLoading: false,
      isUserInfoVisible: false,
      user: {
        name: localStorage.getItem("username") || "Can not find user",
      },
      //for ehr info modal
      isEHRInfoVisible: false,
      ehrData: [],
      //for template info modal
      isTemplateInfoVisible: false,
      templateData: [],
      //for composition info modal
      isCompositionInfoVisible: false,
      compositionData: [],
      //for aql info modal
      isAQLInfoVisible: false,
      aqlData: [],
      isLoadingEHR: false,
      isLoadingTemplate: false,
      isLoadingComposition: false,
      isLoadingAQL: false,
      selectedMethod: null,
      currentMethods: [],
      results: null,
      // the form being edited: the field tree from the backend, the values
      // typed into it, and how many occurrences each repeatable node has
      mode: null,
      templates: [],
      savedForms: [],
      selectedTemplate: '',
      selectedForm: '',
      form: null,
      values: {},
      counts: {},
      ehrid: '',
    };
  },
  computed: {
    filteredMethods() {
      if (this.methodType === 'All') {
        return this.currentMethods;
      }
      return this.currentMethods.filter(method => method.type.includes(this.methodType));
    },
    // The composition the fields currently describe, in the flat format the
    // server is posted: the preview and the POST body are the same object.
    flatPayload() {
      if (!this.form) {
        return {};
      }
      return buildFlatPayload(this.form.root, this.values, this.counts);
    },
    payloadText() {
      return JSON.stringify(this.flatPayload, null, 2);
    },
    missing() {
      if (!this.form) {
        return [];
      }
      return missingRequired(this.form.root, this.values, this.counts);
    },
    conflicts() {
      if (!this.form) {
        return [];
      }
      return conflictingFields(this.form.root, this.values, this.counts);
    },
    // A saved form outlives the template it was built from, and Run and Update
    // need that template on the platform of the session: the listing says which
    // forms still have it, so the page can say so before the click. The backend
    // refuses the same way, in case the listing went stale.
    selectedSaved() {
      return this.savedForms.find(saved => saved.template_id === this.selectedForm) || null;
    },
    templateMissing() {
      return !!this.selectedSaved && this.selectedSaved.template_present === false;
    },
    missingTemplateNote() {
      if (!this.templateMissing) {
        return '';
      }
      const action = this.mode === 'update' ? 'updated' : 'opened';
      return `Template ${this.selectedForm} is not stored on this platform: `
        + `the form cannot be ${action} until the template is uploaded again`;
    },
  },
  provide() {
    // The values and the occurrence counters the form nodes write into. They
    // are provided once, when the page is created, so the page only ever
    // changes their contents and never replaces them: that is what keeps the
    // fields, the payload preview and the posted composition the same object.
    return { formValues: this.values, formCounts: this.counts };
  },
  mounted() {
    this.fetchEHRdata().catch(() => {});
    this.fetchTemplateData().catch(() => {});
    this.fetchCompositionData().catch(() => {});
    this.fetchAQLData().catch(() => {});
    this.currentMethods = this.getMethodsForForm();
  },
  watch: {
    methodType() {
      this.selectedMethod = null;
    },
  },
  methods: {
    getMethodStyle(index) {
      return index === this.selectedMethod
        ? { backgroundColor: '#bad489', color: 'white' } : {};
    },
    getMethodsForForm() {
      // Create generates the field tree from the template, Update regenerates
      // a saved form and keeps the values that still exist, Run reads a saved
      // form to fill and post. The user picks which one: the tool never
      // decides on its own whether a form is created or replaced. The mode
      // travels with the method, because index is the position in the list
      // the radio filter leaves visible, not in this one: reading it by
      // position shows the Create form input under a filtered Delete Form.
      return [
        { label: 'Create Form', type: ['Post'], what: ['form'], mode: 'create' },
        { label: 'Update Form', type: ['Put'], what: ['form'], mode: 'update' },
        { label: 'Run Form', type: ['Run'], what: ['form'], mode: 'run' },
        { label: 'Delete Form', type: ['Del'], what: ['form'], mode: 'delete' },
      ];
    },
    selectMethod(index) {
      this.resultsOK = false;
      this.resultsName = 'form.json';
      this.selectedMethod = index;
      this.mode = (this.filteredMethods[index] || {}).mode || null;
      this.form = null;
      this.clearStore(this.values);
      this.clearStore(this.counts);
      this.results = null;
      if (this.mode === 'create') {
        this.fetchTemplateNames().catch(() => {});
      } else {
        this.fetchSavedForms().catch(() => {});
      }
    },

    // -----------------------------------------------------------------
    // Dropdowns: the templates the server stores, the forms the tool stores
    // -----------------------------------------------------------------
    async fetchTemplateNames() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        const response = await axios.get(`http://${BACKEND_HOST}/template/templates`, {
          method: 'GET',
          headers: authHeaders(),
          timeout: 2000000,
        });
        // A form needs a WebTemplate, and only the ADL 1.4 templates have
        // one: neither platform serves application/openehr.wt+json for an
        // ADL 2 template, so the ADL 2 ids are not offered here.
        this.templates = (response.data.template || [])
          .map(template => template.template_id);
      } catch (error) {
        console.error("Error fetching templates:", error);
        this.handleError(error);
      }
      return this.templates;
    },
    async fetchSavedForms() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        const response = await axios.get(`http://${BACKEND_HOST}/form/forms`, {
          method: 'GET',
          headers: authHeaders(),
          timeout: 2000000,
        });
        this.savedForms = response.data.form.forms || [];
      } catch (error) {
        console.error("Error fetching saved forms:", error);
        this.handleError(error);
      }
      return this.savedForms;
    },
    missingTemplateMark(saved) {
      // the dropdown names the saved forms the platform can no longer serve
      return saved.template_present === false ? ' (template missing)' : '';
    },

    // -----------------------------------------------------------------
    // The form document: generate, regenerate, load, save values, delete
    // -----------------------------------------------------------------
    // Empties one of the two provided objects without replacing it: the form
    // nodes hold the reference they were given when the page was created.
    clearStore(store) {
      for (const key of Object.keys(store)) {
        delete store[key];
      }
    },
    applyForm(document) {
      // Where the WebTemplate gave no list of its own, the openEHR common
      // terminology supplies one: the composition setting is a code phrase
      // whose template inputs are plain text, and typing "238" from memory is
      // not what a form is for. A list the template does offer is kept: it is
      // the archetype's own restriction, narrower than the common codeset.
      applyTerminology(document.root);
      this.form = document;
      this.clearStore(this.values);
      this.clearStore(this.counts);
      Object.assign(this.values, document.values || {});
      this.selectedForm = document.template_id;
      this.selectedTemplate = document.template_id;
    },
    async generateForm() {
      await this.callForm('post', '/form/', this.selectedTemplate,
        `Form for template ${this.selectedTemplate} generated`);
    },
    async regenerateForm() {
      await this.callForm('put', '/form/', this.selectedForm,
        `Form for template ${this.selectedForm} regenerated from the template`);
    },
    async loadForm() {
      await this.callForm('get', '/form/', this.selectedForm,
        `Form for template ${this.selectedForm} loaded`);
    },
    async callForm(method, path, templateid, successNote) {
      this.isLoading = true;
      this.resultsOK = false;
      const url = `http://${BACKEND_HOST}${path}`;
      const config = {
        headers: authHeaders(),
        params: { templateid: templateid },
        timeout: 2000000,
      };
      try {
        // The four form routes take everything in the query string and carry
        // no body, so each one is the plain axios call of the method it is.
        let response;
        if (method === 'get') {
          response = await axios.get(url, config);
        } else if (method === 'delete') {
          response = await axios.delete(url, config);
        } else if (method === 'post') {
          response = await axios.post(url, null, config);
        } else {
          response = await axios.put(url, null, config);
        }
        const document = response.data.form;
        if (!document || !document.root) {
          this.results = this.errorDetail(response.data) || 'No form returned';
          return;
        }
        this.applyForm(document);
        this.resultsOK = true;
        this.results = `${successNote}: ${this.fieldCount(document.root)} fields, `
          + `${Object.keys(document.values || {}).length} values`;
        this.fetchSavedForms().catch(() => {});
      } catch (error) {
        console.error(`Error in ${method} ${path}:`, error);
        this.handleError(error);
      } finally {
        this.isLoading = false;
      }
    },
    fieldCount(root) {
      let total = 0;
      const stack = [root];
      while (stack.length) {
        const node = stack.pop();
        total += (node.fields || []).length;
        stack.push(...(node.children || []));
      }
      return total;
    },
    async saveForm() {
      this.isLoading = true;
      this.resultsOK = false;
      try {
        const response = await axios.put(`http://${BACKEND_HOST}/form/values/`,
          { values: this.values },
          {
            headers: authHeaders(),
            params: { templateid: this.form.template_id },
            timeout: 2000000,
          });
        this.resultsOK = true;
        this.results = JSON.stringify(response.data.form, null, 2);
      } catch (error) {
        console.error("Error in saveForm:", error);
        this.handleError(error);
      } finally {
        this.isLoading = false;
      }
    },
    async deleteForm() {
      this.isLoading = true;
      this.resultsOK = false;
      try {
        const response = await axios.delete(`http://${BACKEND_HOST}/form/`, {
          headers: authHeaders(),
          params: { templateid: this.selectedForm },
          timeout: 2000000,
        });
        this.resultsOK = true;
        this.results = JSON.stringify(response.data.form, null, 2);
        this.form = null;
        this.clearStore(this.values);
        this.clearStore(this.counts);
        this.selectedForm = '';
        this.fetchSavedForms().catch(() => {});
      } catch (error) {
        console.error("Error in deleteForm:", error);
        this.handleError(error);
      } finally {
        this.isLoading = false;
      }
    },

    // -----------------------------------------------------------------
    // Posting the composition: the existing flat composition route does the
    // insert, so the form and the Composition page send exactly the same
    // request and get exactly the same answer.
    // -----------------------------------------------------------------
    async insertComposition() {
      this.isLoading = true;
      this.resultsOK = false;
      try {
        const response = await axios.post(`http://${BACKEND_HOST}/composition/`,
          { composition: JSON.stringify(this.flatPayload) },
          {
            headers: authHeaders(),
            params: {
              ehrid: this.ehrid,
              templateid: this.form.template_id,
              format: 'flat',
            },
            timeout: 2000000,
          });
        this.resultsOK = true;
        this.results = JSON.stringify(response.data.composition, null, 2);
      } catch (error) {
        console.error("Error in insertComposition:", error);
        this.handleError(error);
      } finally {
        this.isLoading = false;
      }
    },

    // -----------------------------------------------------------------
    // Errors: the reason the server gave, never a generic message
    // -----------------------------------------------------------------
    errorDetail(data) {
      // The route wraps its own failure under the entity name, and the
      // platform guard is a plain FastAPI 400: both shapes are read.
      return data?.form?.detail ?? data?.composition?.detail ?? data?.detail ?? data;
    },
    handleError(error) {
      if (error?.response?.status) {
        if (error.response.status === 401) {
          console.error("Unauthorized access. Please login again.");
          this.logout();
          return;
        }
        const detail = this.errorDetail(error.response.data);
        this.results = typeof detail === 'string'
          ? detail
          : JSON.stringify(detail, null, 2);
        return;
      }
      this.results = `The openEHRTool server could not be reached: ${error.message}`;
    },

    //for user info modal
    openUserInfo() {
      this.isUserInfoVisible = true;
    },
    closeModal() {
      this.isUserInfoVisible = false;
    },
    logout() {
      this.isUserInfoVisible = false;
      // Invalidate the backend session (fire and forget)
      const token = localStorage.getItem("authToken");
      if (token) {
        try {
          const req = axios.post(`http://${BACKEND_HOST}/auth/logout`, null, {
            headers: { 'Authorization': `Bearer ${token}` },
          });
          if (req && typeof req.catch === 'function') {
            req.catch(() => {});
          }
        } catch (error) {
          // ignore: the local cleanup below is what matters
        }
      }
      clearAuth(); // Remove token, username and authentication flag
      this.$router.push("/login"); // Redirect to login page
    },
    //for ehr info modal
    async fetchEHRdata() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        this.isLoadingEHR = true;
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/ehrs`,
          { method: 'GET', headers: authHeaders(), timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        this.ehrData = response.data.ehrs;
      } catch (error) {
        console.error("Error fetching data:", error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return;
          }
        }
      } finally {
        this.isLoadingEHR = false;
      }
      return this.ehrData;
    },
    toggleEHRInfoModal() {
      this.isEHRInfoVisible = !this.isEHRInfoVisible;
    },
    async openEHRInfo() {
      this.toggleEHRInfoModal();
      try {
        this.ehrData = await this.fetchEHRdata();
      } catch (error) {
        console.error("Error loading ehrData:", error);
      }
    },
    closeEHRInfo() {
      this.isEHRInfoVisible = false;
    },
    //for template info modal
    async fetchTemplateData() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        this.isLoadingTemplate = true;
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/templates`,
          { method: 'GET', headers: authHeaders(), timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        this.templateData = response.data.templates;
      } catch (error) {
        console.error("Error fetching templates:", error);
        throw error;
      } finally {
        this.isLoadingTemplate = false;
      }
      return this.templateData;
    },
    toggleTemplateInfoModal() {
      this.isTemplateInfoVisible = !this.isTemplateInfoVisible;
    },
    async openTemplateInfo() {
      this.toggleTemplateInfoModal();
      try {
        this.templateData = await this.fetchTemplateData();
      } catch (error) {
        console.error("Error loading templateData:", error);
      }
    },
    closeTemplateInfo() {
      this.isTemplateInfoVisible = false;
    },
    //for composition info modal
    toggleCompositionInfoModal() {
      this.isCompositionInfoVisible = !this.isCompositionInfoVisible;
    },
    async fetchCompositionData() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        this.isLoadingComposition = true;
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/compositions`,
          { method: 'GET', headers: authHeaders(), timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        this.compositionData = response.data.compositions;
      } catch (error) {
        console.error("Error fetching compositions:", error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return;
          }
        }
      } finally {
        this.isLoadingComposition = false;
      }
      return this.compositionData;
    },
    async openCompositionInfo() {
      this.toggleCompositionInfoModal();
      try {
        this.compositionData = await this.fetchCompositionData();
      } catch (error) {
        console.error("Error loading compositionData:", error);
      }
    },
    closeCompositionInfo() {
      this.isCompositionInfoVisible = false;
    },
    //for aql info modal
    toggleAQLInfoModal() {
      this.isAQLInfoVisible = !this.isAQLInfoVisible;
    },
    async fetchAQLData() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        this.isLoadingAQL = true;
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/queries`,
          { method: 'GET', headers: authHeaders(), timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        this.aqlData = response.data.queries;
      } catch (error) {
        console.error("Error fetching queries:", error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return;
          }
        }
      } finally {
        this.isLoadingAQL = false;
      }
      return this.aqlData;
    },
    async openAQLInfo() {
      this.toggleAQLInfoModal();
      try {
        this.aqlData = await this.fetchAQLData();
      } catch (error) {
        console.error("Error loading aqlData:", error);
      }
    },
    closeAQLInfo() {
      this.isAQLInfoVisible = false;
    },
    async saveResultsToFile() {
      const content = this.results;
      const fileExtension = this.resultsName.split('.').pop().toLowerCase();
      const mimeType = fileExtension === 'xml' ? 'application/xml' : 'application/json';
      const blob = new Blob([content], { type: mimeType });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = this.resultsName;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    },
  },
});
</script>

<style scoped>
#app {
  display: flex;
  margin-top: 0px;
}



h1 {
  margin-top: 0;
  /* Ensure the title has no space from the top */
  color: #333;
  font-size: 32px;
  font-weight: bold;
  text-align: center;
  padding-top: 0px;
  /* Add some padding on top if needed */
}

.main-content {
  width: calc(100% - 290px);
  flex: 1;
  margin-left: 260px;
  margin-right: 60px;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  box-sizing: border-box;
  z-index: 0;
}


.method-selection-zone {
  /* margin-top: 0px;
  margin-left: 60px;
  width: 150px;
  background: #f4f4f4;
  padding: 20px;
  display: flex;
  flex-direction: column; */
  position: fixed;
  /* Fix the method selection on the left */
  top: 0;
  left: 50px;
  width: 190px;
  /* You can adjust this width as needed */
  height: 100%;
  /* Take up the full height */
  background: #f4f4f4;
  /* padding: 20px; */
  overflow-y: auto;
  /* Allow vertical scrolling within the method section */
  /* z-index: 10; Ensure it's on top */
  z-index: 10;
}

.method-item {
  margin-bottom: 15px;
  padding: 10px 10px;
  border: 2px solid #ddd;
}

.method-item button {
  width: 100%;
}

.parameter-container {
  width: 100%;
  /* max-width: 1000px; */
  background-color: #f0f0f0;
  padding: 20px;
  padding-top: 10px;
  margin-bottom: 20px;
  margin-top: 0px;
  border-radius: 8px;
  box-sizing: border-box;
  display: flex;
  justify-content: center;
}


.parameter-form {
  flex: 0 0 90%;
  /* background-color: white; */
  box-sizing: border-box;
}


.parameters-title {
  width: 100%;
}


.parameter-form input,
.parameter-form select {
  width: 100%;
  padding: 10px;
  margin-bottom: 30px;
  border: 1px solid #ccc;
  border-radius: 4px;
  box-sizing: border-box;

}

.parameter-form label {
  display: block;
  margin-bottom: 5px;
}

.parameter-form .action-button {
  background-color: #a5a5a5;
}

.parameter-form .form-group {
  margin-bottom: 30px;
  /* Adjust the spacing between form groups */
}


.results-section {
  width: 100%;
  /* */
  max-width: 100%;
  overflow-x: auto;
  padding: 10px;
  background-color: #fff;
  box-sizing: border-box;
  margin-top: 20px;
}


.results-section pre {
  font-size: 14px;
  text-align: left;
  max-width: 100%;
  overflow-x: auto;
  white-space: pre-wrap;
  /* Or pre-line if you want to break lines more aggressively */
  word-break: break-word;
  /* Very important */
}

.separator {
  height: 1px;
  background-color: #ccc;
  margin: 20px 0;
}

.results-container {
  /* width: 100%; */
  /* overflow-x: auto; */
  /* Enable horizontal scrolling */
  /* overflow-y: hidden; */
  /* Disable vertical scrolling */
  /* white-space: nowrap; */
  /* Prevent text wrapping */
  /* padding: 10px;
  border: 1px solid #ccc;
  margin-bottom: 10px; */
  width: 100%;
  overflow-x: hidden;
  overflow-y: visible;
}



.results-content {
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
  box-sizing: border-box;
}


.results-content pre {
  white-space: pre-wrap;
  word-break: break-word;
  overflow-x: auto;
  margin: 0;
  padding: 10px;
  background-color: #f8f8f8;
  border: 1px solid #eee;
  border-radius: 4px;
  margin-top: 10px;
  /* max-width: 100%; */
  /* box-sizing: border-box; */
}


.no-method {
  display: flex;
  justify-content: left;
  align-items: left;
  height: 100px;
}


.action-group {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: 30px;
}

.method-title {
  background: #bad489
}

.radio-group {
  display: flex;
  flex-wrap: wrap;
  gap: 3px;
  padding-top: 5px;
  padding-bottom: 5px;
  /* padding-left: 5px;
  padding-right: 5px; */
  /* Adjust the gap between the radio buttons */
}

.radio-group label {
  display: flex;
  align-items: center;
  font-size: 11px;
  /* Smaller label size */
}

.radio-group input {
  margin-right: 0px;
  /* Space between radio button and label text */
}


.radio-group-container {
  border: 2px solid #007BFF;
  /* Blue border around radio buttons area */
  padding: 0px;
  padding-bottom: 5px;
  /* Space between radio buttons and the border */
  border-radius: 5px;
  /* Optional: rounded corners */
  margin-bottom: 30px;
}

/* The form editor: the generated field tree and the flat composition it
   describes. */
.input-section {
  margin-bottom: 10px;
}

.form-group {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.form-group label {
  font-size: 0.8em;
  min-width: 90px;
  text-align: right;
}

.form-group input,
.form-group select {
  font-size: 0.8em;
  width: 260px;
}

.form-note {
  font-size: 0.7em;
  font-style: italic;
  color: #cfcfcf;
  margin: 4px 0;
}

.form-editor {
  margin-top: 12px;
}

.form-editor-header {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.form-version {
  font-size: 0.7em;
  font-style: italic;
  color: #cfcfcf;
}

.form-warning {
  font-size: 0.75em;
  color: #ff8f7a;
  margin: 4px 0;
}

.form-payload h4 {
  font-size: 0.8em;
  margin: 8px 0 4px 0;
}

.form-payload pre {
  font-size: 0.7em;
  max-height: 300px;
  overflow: auto;
}

.action-button {
  display: flex;
  justify-content: center;
}
</style>
