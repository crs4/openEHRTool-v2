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
      <h3><i>Demographic Methods</i></h3>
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
            <input type="radio" v-model="methodType" value="Put" />
            Put
          </label>
          <label>
            <input type="radio" v-model="methodType" value="Delete" />
            Delete
          </label>
        </div>
      </div>

      <div v-if="!isFerroehr" class="no-method">
        <p>The demographic domain is only supported on FerroEHR. Log in with a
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
                  <select v-else-if="param.type === 'select'" v-model="param.value" class="form-select">
                    <option disabled value="">{{ placeholderText }}</option>
                    <option v-for="optionValue in this[param.optionsKey]" :key="optionValue" :value="optionValue">
                      {{ optionValue }}
                    </option>
                  </select>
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
  name: 'DemographicPage',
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
      labelBody: null,
      bodyText: '',
      results: null,
      isLoadingEHR: false,
      isLoadingTemplate: false,
      isLoadingComposition: false,
      isLoadingAQL: false,
      partyTypes: ['person', 'organisation', 'role', 'group', 'agent'],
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
    placeholderText() {
      return 'Select Party Type';
    }
  },
  mounted() {
    this.fetchEHRdata();
    this.fetchTemplateData().catch(() => {});
    this.fetchCompositionData();
    this.fetchAQLData();
    this.currentMethods = this.getMethodsForDemographic();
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
        { body: false, label: '' },
        { body: true, label: 'Party JSON' },
        { body: true, label: 'Party JSON' },
        { body: false, label: '' },
        { body: false, label: '' },
        { body: true, label: 'Tags JSON' },
        { body: false, label: '' },
        { body: false, label: '' },
        { body: false, label: '' },
        { body: true, label: 'Contribution JSON' },
        { body: true, label: 'Relationship JSON' },
        { body: false, label: '' },
        { body: true, label: 'Relationship JSON' },
        { body: false, label: '' },
        { body: false, label: '' },
        { body: false, label: '' },
      ];
      return needBody[index] || { body: false, label: '' };
    },
    selectMethod(index) {
      this.resultsOK = false;
      this.resultsName = 'results.json';
      this.currentMethods = this.getMethodsForDemographic();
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
    // The demographic domain is FerroEHR only: party kinds are chosen by
    // the user, never inferred from the payload
    getMethodsForDemographic() {
      const methods = [
        { label: 'Retrieve Party', type: ['Get'] },//1
        { label: 'Create Party', type: ['Post'] },//2
        { label: 'Update Party', type: ['Put'] },//3
        { label: 'Delete Party', type: ['Delete'] },//4
        { label: 'Retrieve Party Tags', type: ['Get'] },//5
        { label: 'Replace Party Tags', type: ['Put'] },//6
        { label: 'Delete Party Tag', type: ['Delete'] },//7
        { label: 'Retrieve Versioned Party', type: ['Get'] },//8
        { label: 'Retrieve Demographic Contribution', type: ['Get'] },//9
        { label: 'Create Demographic Contribution', type: ['Post'] },//10
        { label: 'Create Party Relationship', type: ['Post'] },//11
        { label: 'Retrieve Party Relationship', type: ['Get'] },//12
        { label: 'Update Party Relationship', type: ['Put'] },//13
        { label: 'Delete Party Relationship', type: ['Delete'] },//14
        { label: 'Retrieve Reverse Relationships', type: ['Get'] },//15
        { label: 'Retrieve Versioned Party Relationship', type: ['Get'] },//16
      ];
      return methods;
    },

    // Get actions associated with the selected method
    getActionsForMethod(index) {
      const actions = [
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_party_get' }],//1
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_party_post' }],//2
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_party_put' }],//3
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_party_delete' }],//4
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_tags_get' }],//5
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_tags_put' }],//6
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_tag_delete' }],//7
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_versioned_party' }],//8
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_contribution_get' }],//9
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_contribution_post' }],//10
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_relationship_post' }],//11
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_relationship_get' }],//12
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_relationship_put' }],//13
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_relationship_delete' }],//14
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_reverse_relationships' }],//15
        [{ label: 'Clear Input', action: 'clear_all' }, { label: 'Submit', action: 'submit_versioned_relationship' }],//16
      ];
      return actions[index] || [];
    },
    // Get input parameters for the selected method
    getParamsForMethod(index) {
      const params = [
        [//1
          { label: "Party Type", value: "", type: "select", optionsKey: 'partyTypes', placeholder: "Select Party Type" },
          { label: "Party Id", value: "", type: "text", placeholder: "Party Uid" },
        ],
        [//2
          { label: "Party Type", value: "", type: "select", optionsKey: 'partyTypes', placeholder: "Select Party Type" },
        ],
        [//3
          { label: "Party Type", value: "", type: "select", optionsKey: 'partyTypes', placeholder: "Select Party Type" },
          { label: "Party Id", value: "", type: "text", placeholder: "Party Uid" },
          { label: "Version Id (If-Match)", value: "", type: "text", placeholder: "Optional current version id" },
        ],
        [//4
          { label: "Party Type", value: "", type: "select", optionsKey: 'partyTypes', placeholder: "Select Party Type" },
          { label: "Party Id", value: "", type: "text", placeholder: "Party Uid" },
        ],
        [//5
          { label: "Party Type", value: "", type: "select", optionsKey: 'partyTypes', placeholder: "Select Party Type" },
          { label: "Party Id", value: "", type: "text", placeholder: "Party Uid" },
        ],
        [//6
          { label: "Party Type", value: "", type: "select", optionsKey: 'partyTypes', placeholder: "Select Party Type" },
          { label: "Party Id", value: "", type: "text", placeholder: "Party Uid" },
        ],
        [//7
          { label: "Party Type", value: "", type: "select", optionsKey: 'partyTypes', placeholder: "Select Party Type" },
          { label: "Party Id", value: "", type: "text", placeholder: "Party Uid" },
          { label: "Tag Key", value: "", type: "text", placeholder: "Tag key to remove" },
        ],
        [//8
          { label: "Party Id", value: "", type: "text", placeholder: "Party Uid" },
          { label: "Data", value: "", type: "text", placeholder: "versionedinfo | versionedhistory | datetime | version uid | (empty = latest)" },
        ],
        [//9
          { label: "Contribution Id", value: "", type: "text", placeholder: "Contribution Uid" },
        ],
        [//10
        ],
        [//11
        ],
        [//12
          { label: "Relationship Id", value: "", type: "text", placeholder: "Relationship Uid" },
          { label: "Version At Time (optional)", value: "", type: "text", placeholder: "2026-01-01T00:00:00Z" },
        ],
        [//13
          { label: "Relationship Id", value: "", type: "text", placeholder: "Relationship Uid" },
          { label: "Version Id (If-Match)", value: "", type: "text", placeholder: "Optional current version id" },
        ],
        [//14
          { label: "Relationship Id", value: "", type: "text", placeholder: "Relationship Uid" },
          { label: "Version Id (If-Match)", value: "", type: "text", placeholder: "Optional current version id" },
        ],
        [//15
          { label: "Party Id", value: "", type: "text", placeholder: "Party Uid" },
          { label: "Version At Time (optional)", value: "", type: "text", placeholder: "2026-01-01T00:00:00Z" },
        ],
        [//16
          { label: "Versioned Relationship Id", value: "", type: "text", placeholder: "Versioned object Uid" },
          { label: "Data", value: "", type: "text", placeholder: "versionedinfo | versionedhistory | datetime | version uid | (empty = latest)" },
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

      const partyType = this.findParam('Party Type')?.value || '';
      const partyId = this.findParam('Party Id')?.value || '';
      if (this.findParam('Party Type') && !partyType) {
        this.results = 'Party Type is required';
        return;
      }
      if (this.findParam('Party Id') && !partyId) {
        this.results = 'Party Id is required';
        return;
      }

      try {
        this.isLoading = true;
        let partyResults = null;
        if (action === 'submit_party_get') {
          partyResults = await this.getparty(partyType, partyId);
        } else if (action === 'submit_party_post') {
          if (!this.bodyText) {
            this.results = 'Party JSON is required';
            return;
          }
          partyResults = await this.postparty(partyType, this.bodyText);
        } else if (action === 'submit_party_put') {
          if (!this.bodyText) {
            this.results = 'Party JSON is required';
            return;
          }
          const version = this.findParam('Version Id (If-Match)')?.value || '';
          partyResults = await this.putparty(partyType, partyId, this.bodyText, version);
        } else if (action === 'submit_party_delete') {
          partyResults = await this.deleteparty(partyType, partyId);
        } else if (action === 'submit_tags_get') {
          partyResults = await this.getpartytags(partyType, partyId);
        } else if (action === 'submit_tags_put') {
          if (!this.bodyText) {
            this.results = 'Tags JSON is required';
            return;
          }
          partyResults = await this.putpartytags(partyType, partyId, this.bodyText);
        } else if (action === 'submit_tag_delete') {
          const tagKey = this.findParam('Tag Key')?.value || '';
          if (!tagKey) {
            this.results = 'Tag Key is required';
            return;
          }
          partyResults = await this.deletepartytag(partyType, partyId, tagKey);
        } else if (action === 'submit_versioned_party') {
          const data = this.findParam('Data')?.value || '';
          partyResults = await this.getversionedparty(partyId, data);
        } else if (action === 'submit_contribution_get') {
          const contributionId = this.findParam('Contribution Id')?.value || '';
          if (!contributionId) {
            this.results = 'Contribution Id is required';
            return;
          }
          partyResults = await this.getcontribution(contributionId);
        } else if (action === 'submit_contribution_post') {
          if (!this.bodyText) {
            this.results = 'Contribution JSON is required';
            return;
          }
          partyResults = await this.postcontribution(this.bodyText);
        } else if (action === 'submit_relationship_post') {
          if (!this.bodyText) {
            this.results = 'Relationship JSON is required';
            return;
          }
          partyResults = await this.postrelationship(this.bodyText);
        } else if (action === 'submit_relationship_get') {
          const relationshipId = this.findParam('Relationship Id')?.value || '';
          if (!relationshipId) {
            this.results = 'Relationship Id is required';
            return;
          }
          const vat = this.findParam('Version At Time (optional)')?.value || '';
          partyResults = await this.getrelationship(relationshipId, vat);
        } else if (action === 'submit_relationship_put') {
          const relationshipId = this.findParam('Relationship Id')?.value || '';
          if (!relationshipId) {
            this.results = 'Relationship Id is required';
            return;
          }
          if (!this.bodyText) {
            this.results = 'Relationship JSON is required';
            return;
          }
          const version = this.findParam('Version Id (If-Match)')?.value || '';
          partyResults = await this.putrelationship(relationshipId, this.bodyText, version);
        } else if (action === 'submit_relationship_delete') {
          const relationshipId = this.findParam('Relationship Id')?.value || '';
          if (!relationshipId) {
            this.results = 'Relationship Id is required';
            return;
          }
          const version = this.findParam('Version Id (If-Match)')?.value || '';
          partyResults = await this.deleterelationship(relationshipId, version);
        } else if (action === 'submit_reverse_relationships') {
          const vat = this.findParam('Version At Time (optional)')?.value || '';
          partyResults = await this.getreverserelationships(partyId, vat);
        } else if (action === 'submit_versioned_relationship') {
          const versionedId = this.findParam('Versioned Relationship Id')?.value || '';
          if (!versionedId) {
            this.results = 'Versioned Relationship Id is required';
            return;
          }
          const data = this.findParam('Data')?.value || '';
          partyResults = await this.getversionedrelationship(versionedId, data);
        } else {
          this.results = null;
          this.resultsOK = false;
          return;
        }
        this.results = JSON.stringify(partyResults, null, 2);
        this.resultsOK = true;
      }
      catch (error) {
        console.error("Error in executeAction:", error);
        this.results = `Error: ${error.message}`;
      }
      finally {
        this.isLoading = false;
      }
    },

    authHeaders() {
      return { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` };
    },

    async getparty(partytype, partyid) {
      const response = await axios.get(`http://${BACKEND_HOST}/demographic/${partytype}/${partyid}`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async postparty(partytype, party) {
      const response = await axios.post(`http://${BACKEND_HOST}/demographic/${partytype}`,
        { party }, { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async putparty(partytype, partyid, party, version) {
      const response = await axios.put(`http://${BACKEND_HOST}/demographic/${partytype}/${partyid}`,
        { party }, { headers: this.authHeaders(), params: { version }, timeout: 2000000 });
      return response.data;
    },
    async deleteparty(partytype, partyid) {
      const response = await axios.delete(`http://${BACKEND_HOST}/demographic/${partytype}/${partyid}`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async getpartytags(partytype, partyid) {
      const response = await axios.get(`http://${BACKEND_HOST}/demographic/${partytype}/${partyid}/tags`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async putpartytags(partytype, partyid, tags) {
      const response = await axios.put(`http://${BACKEND_HOST}/demographic/${partytype}/${partyid}/tags`,
        { tags }, { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async deletepartytag(partytype, partyid, tagkey) {
      const response = await axios.delete(`http://${BACKEND_HOST}/demographic/${partytype}/${partyid}/tags/${tagkey}`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async getversionedparty(partyid, data) {
      const response = await axios.get(`http://${BACKEND_HOST}/demographic/versioned_party/${partyid}`,
        { headers: this.authHeaders(), params: { data }, timeout: 2000000 });
      return response.data;
    },
    async getcontribution(contributionid) {
      const response = await axios.get(`http://${BACKEND_HOST}/demographic/contribution/${contributionid}`,
        { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async postcontribution(contribution) {
      const response = await axios.post(`http://${BACKEND_HOST}/demographic/contribution`,
        { contribution }, { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async postrelationship(relationship) {
      const response = await axios.post(`http://${BACKEND_HOST}/demographic/party_relationship`,
        { relationship }, { headers: this.authHeaders(), timeout: 2000000 });
      return response.data;
    },
    async getrelationship(relationshipid, versionattime) {
      const response = await axios.get(`http://${BACKEND_HOST}/demographic/party_relationship/${relationshipid}`,
        { headers: this.authHeaders(), params: { version_at_time: versionattime }, timeout: 2000000 });
      return response.data;
    },
    async putrelationship(relationshipid, relationship, version) {
      const response = await axios.put(`http://${BACKEND_HOST}/demographic/party_relationship/${relationshipid}`,
        { relationship }, { headers: this.authHeaders(), params: { version }, timeout: 2000000 });
      return response.data;
    },
    async deleterelationship(relationshipid, version) {
      const response = await axios.delete(`http://${BACKEND_HOST}/demographic/party_relationship/${relationshipid}`,
        { headers: this.authHeaders(), params: { version }, timeout: 2000000 });
      return response.data;
    },
    async getreverserelationships(partyid, versionattime) {
      const response = await axios.get(`http://${BACKEND_HOST}/demographic/party/${partyid}/reverse_relationships`,
        { headers: this.authHeaders(), params: { version_at_time: versionattime }, timeout: 2000000 });
      return response.data;
    },
    async getversionedrelationship(versionedid, data) {
      const response = await axios.get(`http://${BACKEND_HOST}/demographic/versioned_party_relationship/${versionedid}`,
        { headers: this.authHeaders(), params: { data }, timeout: 2000000 });
      return response.data;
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
