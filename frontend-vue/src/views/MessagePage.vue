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
      <h3><i>Message Methods</i></h3>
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
        </div>

        <div class="radio-group">
          <label>
            <input type="radio" v-model="methodType" value="Post" />
            Post
          </label>
        </div>
      </div>

      <div v-if="!isFerroehr" class="no-method">
        <p>The messaging domain is only supported on FerroEHR. Log in with a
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
                </div>

                <div v-if="currentBody" class="form-group">
                  <label>{{ labelBody }}:</label>
                  <textarea v-model="bodyText" rows="12" cols="70" class="big-textarea"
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



export default defineComponent({
  name: 'MessagePage',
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
      currentBody: false,
      labelBody: '',
      bodyText: '',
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
    this.currentMethods = this.getMethodsForMessage();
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
        { body: true, label: 'Message JSON' },//1
        { body: false, label: '' },//2
        { body: true, label: 'Message JSON' },//3
        { body: true, label: 'Message JSON' },//4
      ];
      return needBody[index] || { body: false, label: '' };
    },
    selectMethod(index) {
      this.resultsOK = false;
      this.resultsName = 'results.json';
      this.currentMethods = this.getMethodsForMessage();
      const index2 = this.getIndexByTypeWhat(this.currentMethods, index, this.methodType);
      this.selectedMethod = index;
      this.methodActions = this.getActionsForMethod(index2);
      this.currentParams = this.getParamsForMethod(index2);
      const needBody = this.getNeedBody(index2);
      this.currentBody = needBody.body;
      this.labelBody = needBody.label;
      this.bodyText = '';
      this.results = null;
    },
    // EHR export/import as openEHR MESSAGEs is a FerroEHR-only surface
    getMethodsForMessage() {
      const methods = [
        { label: 'Export Message', type: ['Post'] },//1
        { label: 'Retrieve EHR Export', type: ['Get'] },//2
        { label: 'Import Message', type: ['Post'] },//3
        { label: 'Import Message into EHR', type: ['Post'] },//4
      ];
      return methods;
    },

    // Get actions associated with the selected method
    getActionsForMethod(index) {
      const actions = [
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_message_export' }],//1
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_ehr_export' }],//2
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_message_import' }],//3
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_message_import_ehr' }],//4
      ];
      return actions[index] || [];
    },
    // Get input parameters for the selected method
    getParamsForMethod(index) {
      const params = [
        [//1
        ],
        [//2
          { label: "EHR Id", value: "", type: "text", placeholder: "EHR Uid" },
        ],
        [//3
          { label: "EHR Id (optional)", value: "", type: "text", placeholder: "Target EHR Uid (empty = new EHR)" },
        ],
        [//4
          { label: "EHR Id", value: "", type: "text", placeholder: "Target EHR Uid" },
        ],
      ];
      return params[index] || [];
    },

    findParam(label) {
      return this.currentParams.find(p => p.label === label);
    },

    // Handle action button click
    async executeAction(action) {
      this.results = null;
      if (action === 'clear_all') {
        this.currentParams.forEach(param => { param.value = ''; });
        this.bodyText = '';
        this.results = null;
        this.resultsOK = false;
        return;
      }

      const ehrId = this.findParam('EHR Id')?.value || '';
      if (this.findParam('EHR Id') && !ehrId) {
        this.results = 'EHR Id is required';
        return;
      }

      try {
        this.isLoading = true;
        let messageResults = null;
        if (action === 'submit_message_export') {
          if (!this.bodyText) {
            this.results = 'Message JSON is required';
            return;
          }
          messageResults = await this.exportmessage(this.bodyText);
        } else if (action === 'submit_ehr_export') {
          messageResults = await this.getehrexport(ehrId);
        } else if (action === 'submit_message_import') {
          if (!this.bodyText) {
            this.results = 'Message JSON is required';
            return;
          }
          const target = this.findParam('EHR Id (optional)')?.value || '';
          messageResults = await this.importmessage(this.bodyText, target);
        } else if (action === 'submit_message_import_ehr') {
          if (!this.bodyText) {
            this.results = 'Message JSON is required';
            return;
          }
          messageResults = await this.importmessageehr(ehrId, this.bodyText);
        } else {
          this.results = null;
          this.resultsOK = false;
          return;
        }
        this.results = JSON.stringify(messageResults, null, 2);
        this.resultsOK = true;
      }
      catch (error) {
        console.error("Error in executeAction:", error);
        this.handleError(error);
      }
      finally {
        this.isLoading = false;
      }
    },

    // -----------------------------------------------------------------
    // Errors: the reason the server gave, never a generic message
    // -----------------------------------------------------------------
    errorDetail(data) {
      // The route wraps its own failure under "message", the platform
      // guard is a plain FastAPI 400: both shapes are read.
      return data?.message?.detail ?? data?.detail ?? data;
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

    authHeaders() {
      return { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` };
    },

    async exportmessage(message) {
      const response = await axios.post(`http://${BACKEND_HOST}/message/export`,
        { message }, { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.message;
    },
    async getehrexport(ehrid) {
      const response = await axios.get(`http://${BACKEND_HOST}/message/export/${ehrid}`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.message;
    },
    async importmessage(message, ehrId) {
      const params = {};
      if (ehrId !== '') params.ehr_id = ehrId;
      const response = await axios.post(`http://${BACKEND_HOST}/message/import`,
        { message }, { headers: this.authHeaders(), params, timeout: 2000000 });
      return response.data.message;
    },
    async importmessageehr(ehrid, message) {
      const response = await axios.post(`http://${BACKEND_HOST}/message/import/${ehrid}`,
        { message }, { headers: this.authHeaders(), timeout: 2000000 });
      return response.data.message;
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
  position: fixed;
  /* Fix the method selection on the left */
  top: 0;
  left: 50px;
  width: 190px;
  height: 100%;
  background: #f4f4f4;
  overflow-y: auto;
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
  word-break: break-word;
}

.separator {
  height: 1px;
  background-color: #ccc;
  margin: 20px 0;
}

.results-container {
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
}

.radio-group {
  display: flex;
  flex-wrap: wrap;
  gap: 3px;
  padding-top: 5px;
  padding-bottom: 5px;
}

.radio-group label {
  display: flex;
  align-items: center;
  font-size: 11px;
}

.radio-group input {
  margin-right: 0px;
}


.radio-group-container {
  border: 2px solid #007BFF;
  padding: 0px;
  padding-bottom: 5px;
  border-radius: 5px;
  margin-bottom: 30px;
}


.form-check-group {
  display: flex;
  width: 100%;
  column-gap: 20px;
  margin-bottom: 25px;
}


.form-check {
  display: inline-flex;
  flex-direction: row;
  align-items: center;
  margin-bottom: 0px;
  padding: 0px;
  line-height: 1;
  vertical-align: middle;
  height: auto;
}


.form-check-input {
  margin-bottom: 0px;
  padding: 0px;
  vertical-align: top;
  line-height: 1;
  vertical-align: middle;
}

.form-check-label {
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
