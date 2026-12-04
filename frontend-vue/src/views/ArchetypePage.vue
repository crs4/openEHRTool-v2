<template>
  <div id="app">
    <Sidebar @open-user-info="openUserInfo" />
    <rsidebar @open-ehr-info="openEHRInfo" @open-template-info="openTemplateInfo"
      @open-composition-info="openCompositionInfo" @open-aql-info="openAQLInfo"
      :ehr-open="isEHRInfoVisible" :template-open="isTemplateInfoVisible"
      :composition-open="isCompositionInfoVisible" :aql-open="isAQLInfoVisible" />
    <UserInfoModal v-if="isUserInfoVisible" :isVisible="isUserInfoVisible" :user="user" @close-modal="closeModal"
      @logout="logout" />

    <div class="method-selection-zone">
      <h3><i>Archetype Methods</i></h3>
      <div class="radio-group-container">
        <div class="radio-group">
          <label>
            <input type="radio" v-model="methodType" value="All" />
            All
          </label>
        </div>

        <div class="radio-group">
          <label>
            <input type="radio" v-model="methodType" value="Get" />
            Get
          </label>
          <label>
            <input type="radio" v-model="methodType" value="Post" />
            Post
          </label>
          <label>
            <input type="radio" v-model="methodType" value="Delete" />
            Delete
          </label>
        </div>
      </div>

      <div v-if="!isFerroehr" class="no-method">
        <p>The archetype domain is only supported on FerroEHR. Log in with a
          FerroEHR platform session to use it.</p>
      </div>

      <template v-else>
        <div v-for="(method, index) in filteredMethods" :key="index" class="method-item" :style="getMethodStyle(index)">
          <button @click="selectMethod(index)">{{ method.label }}</button>
        </div>
      </template>
    </div>


    <div class="main-content">
      <!-- Method Actions Section -->
      <div v-if="isFerroehr && selectedMethod !== null" class="actions">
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

              <form @submit.prevent="submitForm">

                <div v-for="(param, index) in currentParams" :key="index" class="form-group">
                  <label>{{ param.label }}:</label>

                  <input v-if="param.type !== 'select'" v-model="param.value" :type="param.type"
                    :placeholder="param.placeholder" />
                  <!-- An id is picked from what the server already holds, not
                       typed from memory: the list is read when the page opens
                       and refreshed whenever the set of ids changes. -->
                  <select v-else v-model="param.value" class="form-select">
                    <option disabled value="">{{ placeholderText }}</option>
                    <option v-for="optionValue in this[param.optionsKey]" :key="optionValue" :value="optionValue">
                      {{ optionValue }}
                    </option>
                  </select>
                  <p
                    v-if="param.type === 'select' && !isLoadingArchetypeNames && (!this[param.optionsKey] || this[param.optionsKey].length === 0)">
                    Could not load the stored archetype list.
                  </p>
                </div>

                <!-- Storing an archetype is a source text: the file fills the
                     textarea below, so what is sent is what is shown. -->
                <div v-if="currentFile" class="file-input">
                  <label>{{ labelFile }}</label>
                  <input type="file" ref="fileInput" @change="handleAdlFileUpload" />
                </div>

                <div v-if="currentBody" class="form-group">
                  <label>{{ labelBody }}:</label>
                  <textarea v-model="bodyText" rows="14" cols="70" class="big-textarea"
                    :placeholder="labelBody"></textarea>
                </div>

                <div class="action-group">
                  <div v-for="(action, index) in methodActions" :key="index" class="action-button">
                    <button @click="executeAction(action.action)">{{ action.label }}</button>
                  </div>
                </div>
              </form>
            </div>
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
                <div class="results-button-save">
                  <button type="submit" @click="saveResultsToFile">Save Results to File</button>
                </div>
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
        <svg width="40" height="40" viewBox="0 0 50 50" xmlns="http://www.w3.org/2000/svg" transform="translate(0, 5)">
          <path d="M40 25H10m0 0l7-7m-7 7l7 7" stroke="black" stroke-width="3" fill="none" />
        </svg>
        <p v-if="isFerroehr">Please select a method from the left methods menu.</p>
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
import { defineComponent } from "vue";
import axios from 'axios';
import Circle4Spinner from '@/components/ui/Circle4Spinner.vue';
import { BACKEND_HOST } from '@/config';
import { clearAuth, getPlatform } from '@/auth';
import { formatAdlResults, errorDetail } from '@/adlresults';



export default defineComponent({
  name: 'ArchetypePage',
  components: {
    Sidebar,
    UserInfoModal,
    rsidebar,
    EHRInfoModal,
    TemplateInfoModal,
    CompositionInfoModal,
    AQLInfoModal,
    Circle4Spinner,
  },
  data() {
    return {
      resultsName: 'results.json',
      methodType: "All",
      resultsOK: false,
      resultsFile: {},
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
      selectedMethod: null,
      methodActions: [],
      currentMethods: [],
      currentParams: [],
      // ids offered by the dropdowns: what the server already holds
      archetypeNames: [],
      isLoadingArchetypeNames: false,
      placeholderText: 'Select a stored archetype',
      currentBody: false,
      labelBody: null,
      bodyText: '',
      currentFile: false,
      labelFile: null,
      results: null,
      isLoadingEHR: false,
      isLoadingTemplate: false,
      isLoadingComposition: false,
      isLoadingAQL: false,
    };
  },
  computed: {
    isFerroehr() {
      return getPlatform() === 'ferroehr';
    },
    filteredMethods() {
      if (this.methodType === 'All') {
        return this.currentMethods;
      } else {
        return this.currentMethods.filter(method => method.type.includes(this.methodType));
      }
    },
  },
  mounted() {
    this.fetchEHRdata();
    this.fetchTemplateData().catch(() => {});
    this.fetchCompositionData();
    this.fetchAQLData();
    this.currentMethods = this.getMethodsForArchetype();
    if (this.isFerroehr) {
      // the dropdowns are fed by the ids already stored on the server
      this.fetchArchetypeNames().catch(() => {});
    }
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
    getIndexByTypeWhat(arr, targetIndex, type) {
      let count = -1;
      for (let i = 0; i < arr.length; i++) {
        const method = arr[i];
        const typeMatch = type === 'All' || method.type.includes(type);

        if (typeMatch) {
          count++;
          if (count === targetIndex) {
            return i;
          }
        }
      }
      return -1;
    },
    getNeedBody(index) {
      const needBody = [
        { body: false, label: '' },//1
        { body: true, label: 'ADL 1.4 Source' },//2
        { body: false, label: '' },//3
        { body: false, label: '' },//4
        { body: false, label: '' },//5
        { body: false, label: '' },//6
        { body: false, label: '' },//7
        { body: false, label: '' },//8
        { body: false, label: '' },//9
        { body: false, label: '' },//10
        { body: true, label: 'ADL2.0 Source' },//11
        { body: true, label: 'ADL2.0 Source' },//12
      ];
      return needBody[index] || { body: false, label: '' };
    },
    // Only the stores take a file: the ADL source is a text file, and reading
    // it fills the same textarea the source would be typed into.
    getNeedFile(index) {
      const needFile = [
        { file: false, label: '' },//1
        { file: true, label: 'Choose ADL 1.4 File' },//2
        { file: false, label: '' },//3
        { file: false, label: '' },//4
        { file: false, label: '' },//5
        { file: false, label: '' },//6
        { file: false, label: '' },//7
        { file: false, label: '' },//8
        { file: false, label: '' },//9
        { file: false, label: '' },//10
        { file: true, label: 'Choose ADL2.0 File' },//11
        { file: true, label: 'Choose ADL2.0 File' },//12
      ];
      return needFile[index] || { file: false, label: '' };
    },
    selectMethod(index) {
      this.resultsOK = false;
      this.resultsName = 'results.json';
      this.currentMethods = this.getMethodsForArchetype();
      const index2 = this.getIndexByTypeWhat(this.currentMethods, index, this.methodType);
      this.selectedMethod = index;
      this.methodActions = this.getActionsForMethod(index2);
      this.currentParams = this.getParamsForMethod(index2);
      const needBody = this.getNeedBody(index2);
      this.currentBody = needBody.body;
      this.labelBody = needBody.label;
      this.bodyText = '';
      const needFile = this.getNeedFile(index2);
      this.currentFile = needFile.file;
      this.labelFile = needFile.label;
      this.results = null;
    },
    // Archetype storage is FerroEHR only; ADL1.4 vs ADL2 are separate methods,
    // the generation is never inferred
    getMethodsForArchetype() {
      const methods = [
        { label: 'List Archetypes ADL1.4', type: ['Get'] },//1
        { label: 'Store Archetype ADL1.4', type: ['Post'] },//2
        { label: 'Retrieve Archetype ADL1.4', type: ['Get'] },//3
        { label: 'Delete Archetype ADL1.4', type: ['Delete'] },//4
        { label: 'Convert Archetype to ADL2.0', type: ['Get'] },//5
        { label: 'List Archetypes ADL2.0', type: ['Get'] },//6
        { label: 'Count Archetypes ADL2.0', type: ['Get'] },//7
        { label: 'List Artefacts ADL2.0', type: ['Get'] },//8
        { label: 'Count Artefacts ADL2.0', type: ['Get'] },//9
        { label: 'Delete Artefact ADL2.0', type: ['Delete'] },//10
        { label: 'Store Archetype ADL2.0', type: ['Post'] },//11
        { label: 'Store Artefact ADL2.0', type: ['Post'] },//12
      ];
      return methods;
    },

    // Get actions associated with the selected method
    getActionsForMethod(index) {
      const actions = [
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_arch_list_adl14' }],//1
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_arch_post_adl14' }],//2
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_arch_get_adl14' }],//3
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_arch_delete_adl14' }],//4
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_arch_convert_adl2' }],//5
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_arch_list_adl2' }],//6
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_arch_count_adl2' }],//7
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_artefact_list_adl2' }],//8
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_artefact_count_adl2' }],//9
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_artefact_delete_adl2' }],//10
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_arch_post_adl2' }],//11
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_artefact_post_adl2' }],//12
      ];
      return actions[index] || [];
    },
    // Get input parameters for the selected method
    getParamsForMethod(index) {
      const params = [
        [//1
          { label: "Offset", value: "", type: "text", placeholder: "Row offset (default 0)" },
          { label: "Fetch", value: "", type: "text", placeholder: "Max ids (default all)" },
        ],
        [//2
        ],
        [//3
          { label: "Archetype Id", value: "", type: "select", optionsKey: "archetypeNames" },
        ],
        [//4
          { label: "Archetype Id", value: "", type: "select", optionsKey: "archetypeNames" },
        ],
        [//5
          { label: "Archetype Id", value: "", type: "select", optionsKey: "archetypeNames" },
        ],
        [//6
          { label: "Offset", value: "", type: "text", placeholder: "Row offset (default 0)" },
          { label: "Fetch", value: "", type: "text", placeholder: "Max ids (default all)" },
        ],
        [//7
        ],
        [//8
          { label: "Offset", value: "", type: "text", placeholder: "Row offset (default 0)" },
          { label: "Fetch", value: "", type: "text", placeholder: "Max ids (default all)" },
        ],
        [//9
        ],
        [//10
          { label: "Artefact Id", value: "", type: "text", placeholder: "openEHR-EHR-TEMPLATE.x.v1.0.0" },
        ],
        [//11
        ],
        [//12
        ],
      ];
      return params[index] || [];
    },

    findParam(label) {
      return this.currentParams.find(p => p.label === label);
    },

    pagingParams() {
      const offset = this.findParam('Offset')?.value || '';
      const fetch = this.findParam('Fetch')?.value || '';
      return { offset, fetch };
    },

    // An ADL file is a source text: it goes into the textarea, so the user sees
    // exactly what is stored, and the server still has the last word on whether
    // the archetype is valid.
    handleAdlFileUpload(event) {
      const file = event.target.files[0];
      if (!file) {
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        const text = String(reader.result);
        if (!text.trim()) {
          this.resultsOK = false;
          this.results = `The file ${file.name} is empty`;
          return;
        }
        this.bodyText = text;
        this.results = null;
      };
      reader.onerror = () => {
        this.resultsOK = false;
        this.results = `Could not read ${file.name}`;
      };
      reader.readAsText(file);
    },

    // Handle action button click
    async executeAction(action) {
      this.results = null;
      if (action === 'clear_all') {
        this.currentParams.forEach(param => { param.value = ''; });
        this.bodyText = '';
        const fileInput = this.$refs.fileInput;
        if (fileInput) {
          fileInput.value = null;
        }
        this.results = null;
        this.resultsOK = false;
        return;
      }

      const archetypeId = this.findParam('Archetype Id')?.value || '';
      if (this.findParam('Archetype Id') && !archetypeId) {
        this.results = 'Archetype Id is required';
        return;
      }
      const artefactId = this.findParam('Artefact Id')?.value || '';
      if (this.findParam('Artefact Id') && !artefactId) {
        this.results = 'Artefact Id is required';
        return;
      }

      try {
        this.isLoading = true;
        let archResults = null;
        if (action === 'submit_arch_list_adl14') {
          const { offset, fetch } = this.pagingParams();
          archResults = await this.listarchetypesadl14(offset, fetch);
        } else if (action === 'submit_arch_post_adl14') {
          if (!this.bodyText) {
            this.results = 'ADL 1.4 Source is required';
            return;
          }
          archResults = await this.storearchetypeadl14(this.bodyText);
          // the stored set just grew: the dropdowns must offer the new id
          this.fetchArchetypeNames().catch(() => {});
        } else if (action === 'submit_arch_get_adl14') {
          this.resultsName = `${archetypeId}.adl`;
          archResults = await this.getarchetypeadl14(archetypeId);
        } else if (action === 'submit_arch_delete_adl14') {
          archResults = await this.deletearchetypeadl14(archetypeId);
          this.fetchArchetypeNames().catch(() => {});
        } else if (action === 'submit_arch_convert_adl2') {
          this.resultsName = `${archetypeId}.adl2.txt`;
          archResults = await this.convertarchetypeadl2(archetypeId);
        } else if (action === 'submit_arch_list_adl2') {
          const { offset, fetch } = this.pagingParams();
          archResults = await this.listarchetypesadl2(offset, fetch);
        } else if (action === 'submit_arch_count_adl2') {
          archResults = await this.countarchetypesadl2();
        } else if (action === 'submit_artefact_list_adl2') {
          const { offset, fetch } = this.pagingParams();
          archResults = await this.listartefactsadl2(offset, fetch);
        } else if (action === 'submit_artefact_count_adl2') {
          archResults = await this.countartefactsadl2();
        } else if (action === 'submit_artefact_delete_adl2') {
          archResults = await this.deleteartefactadl2(artefactId);
        } else if (action === 'submit_arch_post_adl2' || action === 'submit_artefact_post_adl2') {
          // Store Archetype ADL2.0 and Store Artefact ADL2.0 are the template
          // ADL2.0 insert under another label: FerroEHR's
          // definition/template/adl2 endpoint stores any AOM2 artefact, and
          // that is how the artefact list comes to hold archetypes
          if (!this.bodyText) {
            this.results = 'ADL2.0 Source is required';
            return;
          }
          archResults = await this.posttemplateadl2(this.bodyText);
        } else {
          this.results = null;
          this.resultsOK = false;
          return;
        }
        // ADL source stays readable: line breaks are shown, not escaped
        this.results = formatAdlResults(archResults);
        this.resultsOK = true;
      }
      catch (error) {
        console.error("Error in executeAction:", error);
        if (error?.response?.status === 401) {
          console.error("Unauthorized access. Please login again.");
          this.logout();
          return;
        }
        // the reason the server gave, never axios' generic status message
        if (error?.response) {
          const detail = errorDetail(error.response.data);
          this.results = typeof detail === 'string' ? detail : JSON.stringify(detail, null, 2);
        } else {
          this.results = `The openEHRTool server could not be reached: ${error.message}`;
        }
      }
      finally {
        this.isLoading = false;
      }
    },

    authHeaders() {
      return { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` };
    },

    async listarchetypesadl14(offset, fetch) {
      const params = {};
      if (offset !== '') params.offset = offset;
      if (fetch !== '') params.fetch = fetch;
      const response = await axios.get(`http://${BACKEND_HOST}/archetype/adl14/list`,
        { headers: this.authHeaders(), params, timeout: 2000000 });
      return response.data.archetypes;
    },
    // The ids behind the Archetype Id dropdowns: exactly what the list route
    // answers with, so a choice from the tendina is always a stored id.
    async fetchArchetypeNames() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        this.isLoadingArchetypeNames = true;
        const response = await axios.get(`http://${BACKEND_HOST}/archetype/adl14/list`,
          { headers: this.authHeaders(), timeout: 2000000 });
        this.archetypeNames = response.data.archetypes || [];
      } catch (error) {
        console.error("Error fetching stored archetypes:", error);
        this.archetypeNames = [];
      } finally {
        this.isLoadingArchetypeNames = false;
      }
    },
    async storearchetypeadl14(archetype) {
      const response = await axios.post(`http://${BACKEND_HOST}/archetype/adl14`,
        { archetype }, { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.archetype;
    },
    async getarchetypeadl14(archetypeid) {
      const response = await axios.get(`http://${BACKEND_HOST}/archetype/adl14/${archetypeid}`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.archetype;
    },
    async deletearchetypeadl14(archetypeid) {
      const response = await axios.delete(`http://${BACKEND_HOST}/archetype/adl14/${archetypeid}`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.archetype;
    },
    async convertarchetypeadl2(archetypeid) {
      const response = await axios.get(`http://${BACKEND_HOST}/archetype/adl14/${archetypeid}/adl2`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.archetype;
    },
    async listarchetypesadl2(offset, fetch) {
      const params = {};
      if (offset !== '') params.offset = offset;
      if (fetch !== '') params.fetch = fetch;
      const response = await axios.get(`http://${BACKEND_HOST}/archetype/adl2/list`,
        { headers: this.authHeaders(), params, timeout: 2000000 });
      return response.data.archetypes;
    },
    async countarchetypesadl2() {
      const response = await axios.get(`http://${BACKEND_HOST}/archetype/adl2/count`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.count;
    },
    async listartefactsadl2(offset, fetch) {
      const params = {};
      if (offset !== '') params.offset = offset;
      if (fetch !== '') params.fetch = fetch;
      const response = await axios.get(`http://${BACKEND_HOST}/archetype/artefact/adl2`,
        { headers: this.authHeaders(), params, timeout: 2000000 });
      return response.data.artefacts;
    },
    async countartefactsadl2() {
      const response = await axios.get(`http://${BACKEND_HOST}/archetype/artefact/adl2/count`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.count;
    },
    async deleteartefactadl2(artefactid) {
      const response = await axios.delete(`http://${BACKEND_HOST}/archetype/artefact/adl2/${artefactid}`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.artefact;
    },
    // The ADL2.0 stores go through the template ADL2.0 insert: the route reads
    // the artefact id from its own ADL 2 header and FerroEHR accepts any AOM2
    // artefact there, archetype included
    async posttemplateadl2(source) {
      const response = await axios.post(`http://${BACKEND_HOST}/template/`,
        { template: source },
        { headers: this.authHeaders(), params: { adl: 'adl2' }, timeout: 2000000 });
      return response.data.template;
    },

    submitForm() {
      // actions are triggered by their buttons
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
      clearAuth();
      this.$router.push("/login");
    },
    //for ehr info modal
    async fetchEHRdata() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        this.isLoadingEHR = true;
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/ehrs`,
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        const ehrData = response.data.ehrs;
        this.ehrData = ehrData;
      } catch (error) {
        console.error("Error fetching data:", error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return
          }
        }
      }
      finally {
        this.isLoadingEHR = false;
      }
      return this.ehrData;
    },
    toggleEHRInfoModal() {
      this.isEHRInfoVisible = !this.isEHRInfoVisible;
    },
    async openEHRInfo() {
      this.toggleEHRInfoModal()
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
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        const templateData = response.data.templates;
        this.templateData = templateData;
      } catch (error) {
        console.error("Error fetching templates:", error);
        throw error;
      }
      finally {
        this.isLoadingTemplate = false;
      }
      return this.templateData;
    },
    toggleTemplateInfoModal() {
      this.isTemplateInfoVisible = !this.isTemplateInfoVisible;
    },
    async openTemplateInfo() {
      this.toggleTemplateInfoModal()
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
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        const compositionData = response.data.compositions;
        this.compositionData = compositionData;
      } catch (error) {
        console.error("Error fetching compositions:", error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return
          }
        }
      } finally {
        this.isLoadingComposition = false;
      }
      return this.compositionData;
    },
    async openCompositionInfo() {
      this.toggleCompositionInfoModal()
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
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        const aqlData = response.data.queries;
        this.aqlData = aqlData;
      } catch (error) {
        console.error("Error fetching queries:", error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return
          }
        }
      }
      finally {
        this.isLoadingAQL = false;
      }
      return this.aqlData;
    },
    async openAQLInfo() {
      this.toggleAQLInfoModal()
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
      let mimeType = 'application/octet-stream';
      if (fileExtension === 'json') {
        mimeType = 'application/json';
      } else if (fileExtension === 'xml' || fileExtension === 'opt') {
        mimeType = 'application/xml';
      }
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

.method-actions {
  margin-bottom: 0px;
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

.file-input {
  padding: 20px;
  margin-bottom: 30px;
  /* display: flex;
  flex-direction: column; */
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


.form-check-group {
  display: flex;
  /* align-items: center; */
  width: 100%;
  column-gap: 20px;
  margin-bottom: 25px;
  /* margin-left: 30%; */
  /* Ensures the container spans the full width */
}


.form-check {
  display: inline-flex;
  flex-direction: row;
  /* align-items: center; */
  /* margin-right: 0px; */
  /* margin-bottom: 100px; */
  /* min-width: 0px; */
  /* text-align: center; */
  align-items: center;
  margin-bottom: 0px;
  padding: 0px;
  line-height: 1;
  row-gap: 0px;
  height: auto;
  /* padding: 0px; */
}


.form-check-input {
  /* margin-top: 0px; */
  margin-bottom: 0px;
  padding: 0px;
  vertical-align: top;
  line-height: 1;
  vertical-align: middle;
}

.form-check-label {
  /* margin: 0; */
  margin: 0px;
  padding: 0px;
  font-size: 0.7em;
  line-height: 1;
  vertical-align: middle;
}

.results-button-save {
  display: flex;
  justify-content: center;
  margin-bottom: 10px;
  z-index: 1;
}
.big-textarea {
  font-family: monospace;
  font-size: 14px;
}
</style>
