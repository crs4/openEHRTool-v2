<template>
  <div id="app">
    <!-- You can have a global navbar, footer, or other common layout elements here -->
    <Sidebar @open-user-info="openUserInfo" />
    <rsidebar @open-ehr-info="openEHRInfo" @open-template-info="openTemplateInfo"
      @open-composition-info="openCompositionInfo" @open-aql-info="openAQLInfo"
      :ehr-open="isEHRInfoVisible" :template-open="isTemplateInfoVisible"
      :composition-open="isCompositionInfoVisible" :aql-open="isAQLInfoVisible">
    </rsidebar>
    <UserInfoModal v-if="isUserInfoVisible" :isVisible="isUserInfoVisible" :user="user" @close-modal="closeModal"
      @logout="logout" />
    <div class="main-content">
      <!-- Your main content goes here -->
      <div v-if="isLoadingDashboard" class="flex justify-center items-center dashboard-spinner">
        <RotateSquare2 :size="'100px'" :background="'#ff5733'"></RotateSquare2>
      </div>
      <!-- Server panel: the same labelled rows on EHRbase and on FerroEHR -->
      <MyCardComponent class='server-card'>
        <CardContent>
          <div class="server-head">
            <span class="status-pill" :class="statusClass">{{ serverStatus }}</span>
            <span class="server-platform">{{ platformLabel }} server</span>
            <div class="server-actions">
              <button type="button" class="details-toggle" :disabled="isLoadingDashboard"
                @click="fetchDashboardData()">
                {{ isLoadingDashboard ? 'Checking…' : 'Refresh' }}
              </button>
              <button type="button" class="details-toggle" v-if="serverDetails.length"
                @click="showServerDetails = !showServerDetails">
                {{ showServerDetails ? 'Hide details' : detailsLabel }}
              </button>
            </div>
          </div>
          <dl class="server-facts">
            <div class="fact" v-for="row in serverInfo" :key="row.label">
              <dt>{{ row.label }}</dt>
              <dd>{{ row.value }}</dd>
            </div>
          </dl>
          <dl class="server-facts" v-if="showServerDetails">
            <div class="fact" v-for="row in serverDetails" :key="row.label">
              <dt>{{ row.label }}</dt>
              <dd>{{ row.value }}</dd>
            </div>
          </dl>
        </CardContent>
      </MyCardComponent>
      <!-- Metrics -->
      <div class="kpi-grid">
        <MyStatTile label="EHR" :value="metrics.ehrsCount" :sub="ehrSub" />
        <MyStatTile label="Compositions" :value="metrics.compositionsCount" :sub="compositionSub" />
        <MyStatTile label="Templates" :value="metrics.templatesCount" :sub="templateSub"
          :ratio="templateRatio" />
        <MyStatTile label="Archetypes" :value="metrics.archetypesCount" />
        <MyStatTile label="AQL queries" :value="metrics.aqlsCount" />
      </div>
      <!-- Charts -->
      <div class="chart-grid">
        <MyCardComponent class='chart-card'>
          <CardContent>
            <h2 class='chart-title'>EHRs by number of compositions</h2>
            <div class="chart-frame">
              <MyBarChart v-if="hasData(barData)" :data="barChartData" :key="barChartKey" />
              <p v-else class="chart-empty">{{ emptyChartMessage }}</p>
            </div>
          </CardContent>
        </MyCardComponent>

        <MyCardComponent class='chart-card'>
          <CardContent>
            <h2 class='chart-title'>Compositions over time</h2>
            <div class="chart-frame">
              <MyBarChart v-if="hasData(timeData)" :data="timeChartData" :key="timeChartKey" />
              <p v-else class="chart-empty">{{ emptyChartMessage }}</p>
            </div>
          </CardContent>
        </MyCardComponent>

        <MyCardComponent class='chart-card'>
          <CardContent>
            <h2 class='chart-title'>Compositions per template</h2>
            <div class="chart-frame">
              <MyPieChart v-if="hasData(pieData)" :data="pieChartData" :key="pieChartKey" />
              <p v-else class="chart-empty">{{ emptyChartMessage }}</p>
            </div>
          </CardContent>
        </MyCardComponent>

        <MyCardComponent class='chart-card'>
          <CardContent>
            <h2 class='chart-title'>Compositions per type</h2>
            <div class="chart-frame">
              <MyPieChart v-if="hasData(nameData)" :data="nameChartData" :key="nameChartKey" />
              <p v-else class="chart-empty">{{ emptyChartMessage }}</p>
            </div>
          </CardContent>
        </MyCardComponent>

        <MyCardComponent class='chart-card'>
          <CardContent>
            <h2 class='chart-title'>Top EHR by compositions</h2>
            <div class="chart-frame">
              <MyBarChart v-if="hasData(topEhrs)" :data="topEhrChartData" horizontal
                :key="topEhrChartKey" />
              <p v-else class="chart-empty">{{ emptyChartMessage }}</p>
            </div>
          </CardContent>
        </MyCardComponent>

        <MyCardComponent class='chart-card'>
          <CardContent>
            <h2 class='chart-title'>EHR activity</h2>
            <div class="chart-frame">
              <MyDoughnutChart v-if="hasData(activityData)" :data="activityChartData"
                :key="activityChartKey" />
              <p v-else class="chart-empty">{{ emptyChartMessage }}</p>
            </div>
          </CardContent>
        </MyCardComponent>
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
import axios from 'axios';  // Import axios for making HTTP requests
import MyCardComponent from "@/components/ui/MyCardComponent.vue";
import CardContent from "@/components/ui/CardContent.vue";
import MyBarChart from '@/components/MyBarChart.vue'; // Import the chart compone
import MyPieChart from '@/components/MyPieChart.vue'; // Import the PieChart component
import MyDoughnutChart from '@/components/MyDoughnutChart.vue';
import MyStatTile from '@/components/ui/MyStatTile.vue';
import RotateSquare2 from '@/components/ui/RotateSquare2.vue'; // Import the RotateSquare2 
import { BACKEND_HOST } from '@/config';
import { clearAuth } from '@/auth';
import { colorsFor } from '@/components/chartPalette';
// component

export default defineComponent({
  name: 'HomePage',
  components: {
    Sidebar,
    UserInfoModal,
    rsidebar,
    EHRInfoModal,
    TemplateInfoModal,
    CompositionInfoModal,
    AQLInfoModal,
    MyBarChart,
    MyPieChart,
    MyDoughnutChart,
    MyStatTile,
    MyCardComponent,
    CardContent,
    RotateSquare2,
  },
  data() {
    return {
      //for user info modal
      isLoadingDashboard: false,
      isLoadingEHR: false,
      isLoadingTemplate: false,
      isLoadingComposition: false,
      isLoadingAQL: false,
      isUserInfoVisible: false,
      user: {
        name: localStorage.getItem("username") || "Can not find user",
        platform: localStorage.getItem("platform") || "ehrbase",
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
      metrics: {
        ehrsCount: "",
        ehrsInUse: "",
        emptyEhrs: "",
        compositionsCount: "",
        templatesCount: "",
        templatesInUse: "",
        archetypesCount: "",
        aqlsCount: "",
      },
      // the raw maps the backend sends, kept so a card can show an empty state
      barData: {},
      timeData: {},
      pieData: {},
      nameData: {},
      topEhrs: {},
      activityData: {},
      barChartData: {
        labels: [],
        datasets: [
          {
            type: 'bar',
            label: 'EHR',
            data: [],
            backgroundColor: 'rgba(30, 86, 150, 0.75)',
            borderColor: '#1e5696',
            borderWidth: 1,
            borderRadius: 3,
          },
        ],
      },
      timeChartData: {
        labels: [],
        datasets: [
          {
            type: 'bar',
            label: 'Compositions',
            data: [],
            backgroundColor: 'rgba(186, 212, 137, 0.9)',
            borderColor: '#8fae5d',
            borderWidth: 1,
            borderRadius: 3,
          },
        ],
      },
      topEhrChartData: {
        labels: [],
        datasets: [
          {
            type: 'bar',
            label: 'Compositions',
            data: [],
            backgroundColor: 'rgba(111, 168, 220, 0.8)',
            borderColor: '#1e5696',
            borderWidth: 1,
            borderRadius: 3,
          },
        ],
      },
      pieChartData: {
        labels: [],
        datasets: [
          {
            type: 'pie', // Add this line to specify the chart type
            data: [],
            label: "Compositions per Template",
            backgroundColor: [],
            hoverBackgroundColor: [],
            borderWidth: 1,
          },
        ],
      },
      nameChartData: {
        labels: [],
        datasets: [
          {
            type: 'pie',
            data: [],
            label: "Compositions per type",
            backgroundColor: [],
            hoverBackgroundColor: [],
            borderWidth: 1,
          },
        ],
      },
      activityChartData: {
        labels: [],
        datasets: [
          {
            type: 'doughnut',
            data: [],
            label: "EHR",
            backgroundColor: [],
            hoverBackgroundColor: [],
            borderWidth: 1,
          },
        ],
      },
      info: {},
      serverInfo: [],
      serverDetails: [],
      showServerDetails: false,
      barChartKey: 0,
      pieChartKey: 0,
      timeChartKey: 0,
      nameChartKey: 0,
      topEhrChartKey: 0,
      activityChartKey: 0,
    };
  },
  mounted() {
    // Fetch data when the component is first mounted
    this.fetchDashboardData();
    this.fetchEHRdata();
    this.fetchTemplateData().catch(() => {});
    this.fetchCompositionData();
    this.fetchAQLData();
  },
  watch: {
  },
  computed: {
    platformLabel() {
      return this.user.platform === 'ferroehr' ? 'FerroEHR' : 'EHRbase';
    },
    serverStatus() {
      const row = this.serverInfo.find((item) => item.label === 'Status');
      return row ? row.value : 'Unknown';
    },
    statusClass() {
      const status = String(this.serverStatus).toLowerCase();
      if (status === 'up') {
        return 'status-up';
      }
      if (status === 'unavailable' || status === 'down') {
        return 'status-down';
      }
      return 'status-unknown';
    },
    emptyChartMessage() {
      return 'Nothing stored on this server yet';
    },
    detailsLabel() {
      const count = this.serverDetails.length;
      return `${count} more ${count === 1 ? 'field' : 'fields'}`;
    },
    ehrSub() {
      const inUse = this.numberOrNull(this.metrics.ehrsInUse);
      const empty = this.numberOrNull(this.metrics.emptyEhrs);
      if (inUse === null || empty === null) {
        return '';
      }
      return `${inUse} in use · ${empty} without compositions`;
    },
    compositionSub() {
      const total = this.numberOrNull(this.metrics.compositionsCount);
      const ehrs = this.numberOrNull(this.metrics.ehrsCount);
      if (total === null || !ehrs) {
        return '';
      }
      return `${(total / ehrs).toFixed(1)} per EHR`;
    },
    templateSub() {
      const inUse = this.numberOrNull(this.metrics.templatesInUse);
      if (inUse === null) {
        return '';
      }
      return `${inUse} in use`;
    },
    templateRatio() {
      const inUse = this.numberOrNull(this.metrics.templatesInUse);
      const total = this.numberOrNull(this.metrics.templatesCount);
      if (inUse === null || !total) {
        return null;
      }
      return inUse / total;
    },
  },
  methods: {
    numberOrNull(value) {
      return typeof value === 'number' ? value : null;
    },
    hasData(source) {
      return !!source && Object.keys(source).length > 0;
    },
    // ehr ids and template ids are long: the chart labels stay readable
    shortLabel(text, max) {
      const label = String(text);
      return label.length > max ? `${label.slice(0, max - 1)}…` : label;
    },
    // one {label: value} map into one chart.js dataset, then force a redraw
    applySeries(chart, source, { key, maxLabel = 0, perSlice = false }) {
      const entries = Object.entries(source || {});
      chart.labels = entries.map(([label]) =>
        maxLabel ? this.shortLabel(label, maxLabel) : label
      );
      chart.datasets[0].data = entries.map(([, value]) => value);
      const colors = perSlice
        ? colorsFor(entries.length)
        : [chart.datasets[0].backgroundColor];
      chart.datasets[0].backgroundColor = perSlice ? colors : chart.datasets[0].backgroundColor;
      chart.datasets[0].hoverBackgroundColor = colors;
      this[key] += 1;
    },
    activitySource() {
      const inUse = this.numberOrNull(this.metrics.ehrsInUse);
      const empty = this.numberOrNull(this.metrics.emptyEhrs);
      if (inUse === null || empty === null) {
        return {};
      }
      return { 'With compositions': inUse, 'Without compositions': empty };
    },
    async fetchDashboardData() {
      try {
        this.isLoadingDashboard = true;
        // Replace with your Flask API endpoint
        const response = await axios.get(`http://${BACKEND_HOST}/dashboard`,
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 }); // Adjust the URL to your Flask API
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        const data = response.data.dashboard_data || {};
        this.metrics = data.metrics || {};
        this.info = Object(data.info);
        this.serverInfo = data.serverInfo || [];
        this.serverDetails = data.serverDetails || [];
        this.barData = data.barData || {};
        this.timeData = data.timeData || {};
        this.pieData = data.pieData || {};
        this.nameData = data.nameData || {};
        this.topEhrs = data.topEhrs || {};
        this.activityData = this.activitySource();
        this.applySeries(this.barChartData, this.barData, { key: 'barChartKey', maxLabel: 10 });
        this.applySeries(this.timeChartData, this.timeData, { key: 'timeChartKey' });
        this.applySeries(this.pieChartData, this.pieData, { key: 'pieChartKey', maxLabel: 26, perSlice: true });
        this.applySeries(this.nameChartData, this.nameData, { key: 'nameChartKey', maxLabel: 26, perSlice: true });
        this.applySeries(this.topEhrChartData, this.topEhrs, { key: 'topEhrChartKey', maxLabel: 14 });
        this.applySeries(this.activityChartData, this.activityData, { key: 'activityChartKey', perSlice: true });
        // keep the user modal in sync with the server the dashboard talks to
        this.user.version = this.info.ehrbase_version || this.info.server_version || "";
        this.user.platform = this.info.platform || this.user.platform;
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
        this.isLoadingDashboard = false;
      }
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
    sleep(ms) {
      return new Promise(resolve => setTimeout(resolve, ms));
    },
    async fetchEHRdata() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        this.isLoadingEHR = true;
        // await this.sleep(5000);
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/ehrs`,
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        console.log(response)
        const ehrData = response.data.ehrs;
        this.ehrData = ehrData;
        console.log('this.ehrData', this.ehrData);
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
      // this.ehrData = ['ehr1', 'ehr2', 'ehr3', 'ehr4', 'ehr5', 'ehr6', 'ehr7', 'ehr8', 'ehr9', 'ehr10'];
      return this.ehrData;
    },
    toggleEHRInfoModal() {
      this.isEHRInfoVisible = !this.isEHRInfoVisible;
    },
    async openEHRInfo() {
      this.toggleEHRInfoModal()
      //this.isEHRInfoVisible = true;
      try {
        this.ehrData = await this.fetchEHRdata();
      } catch (error) {
        console.error("Error loading ehrData:", error);
      }
      this.isLoadingEHR = false;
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
        // await this.sleep(20000);
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/templates`,
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        // Assuming the backend returns data in this structure
        console.log(response)
        const templateData = response.data.templates;
        this.templateData = templateData;
        console.log('this.templateData', this.templateData);
      } catch (error) {
        console.error("Error fetching templates:", error);
        throw error;
      }
      finally {
        this.isLoadingTemplate = false;
      }
      //       this.templateData = [{ 'template_id': 'template1', 'concept': 'template1', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template2', 'concept': 'template2', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template3', 'concept': 'template3', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template4', 'concept': 'template4', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template5', 'concept': 'template5', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template6', 'concept': 'template6', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template7', 'concept': 'template7', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template8', 'concept': 'template8', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template9', 'concept': 'template9', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' },
      // { 'template_id': 'template10', 'concept': 'template10', 'archetype_id': 'openEHR-EHR-COMPOSITION.report.v1', 'created_timestamp': '2024-12-19T11:06:33.781Z' }];
      return this.templateData;
    },
    toggleTemplateInfoModal() {
      this.isTemplateInfoVisible = !this.isTemplateInfoVisible;
    },
    async openTemplateInfo() {
      this.toggleTemplateInfoModal()
      //this.isTemplateInfoVisible = true;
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

    // Fetch composition data here
    async fetchCompositionData() {
      if (!localStorage.getItem("authToken")) {
        return;
      }
      try {
        this.isLoadingComposition = true;
        // await this.sleep(20000);
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/compositions`,
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        console.log(response)
        const compositionData = response.data.compositions;
        this.compositionData = compositionData;
        console.log('this.compositionData', this.compositionData);
      } catch (error) {
        console.error("Error fetching compositions:", error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return
          }
        }
      }
      finally {
        this.isLoadingComposition = false;
      }
      //      this.compositionData = ['composition1', 'composition2', 'composition3', 'composition4', 'composition5', 'composition6', 'composition7', 'composition8', 'composition9', 'composition10'];
      return this.compositionData;
    },
    async openCompositionInfo() {
      this.toggleCompositionInfoModal()
      //this.isCompositionInfoVisible = true;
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
      // Fetch AQL data here
      try {
        this.isLoadingAQL = true;
        // await this.sleep(20000);
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/queries`,
          { method: 'GET', headers: { 'Authorization': `Bearer ${localStorage.getItem("authToken")}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        const aqlData = response.data.queries;
        this.aqlData = aqlData;
        console.log('this.aqlData', this.aqlData);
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
      // this.aqlData = [{ 'name': 'org.ehrbase.local:aql1', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql2', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql3', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql4', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql5', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql6', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql7', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql8', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql9', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' },
      // { 'name': 'org.ehrbase.local:aql10', 'version': '1.0.0', 'saved': '2025-01-08T12:25:24.138234Z' }
      // ];
      return this.aqlData;
    },
    async openAQLInfo() {
      this.toggleAQLInfoModal()
      //this.isAQLInfoVisible = true;
      try {
        this.aqlData = await this.fetchAQLData();
      } catch (error) {
        console.error("Error loading aqlData:", error);
      }
    },
    closeAQLInfo() {
      this.isAQLInfoVisible = false;
    },
  },
});
</script>

<style scoped>
#app {
  display: flex;
  margin-top: 0px;
}

.main-content {
  /* the sidebars are fixed: the page owns the rest of the width, and
     min-width lets the grids below actually shrink instead of overflowing */
  flex: 1;
  min-width: 0;
  padding-top: 0px;
  padding-left: 60px;
  padding-right: 60px;
  margin-top: 0px;
  margin-left: 20px;
  margin-right: 20px;
}

/* Every card sizes to its content: the fixed heights the old rules gave the
   cards are what made the info panel spill over the tiles below it */
.card.server-card {
  padding: 14px 18px;
  margin: 0 0 16px;
  border: 1px solid #e3e3e3;
  border-radius: 10px;
  background-color: #fff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
}

.card.chart-card {
  padding: 12px 14px;
  margin: 0;
  border: 1px solid #e3e3e3;
  border-radius: 10px;
  background-color: #fff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
}

.server-head {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}

.status-pill {
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.status-up {
  background-color: #bad489;
  color: #2f4a12;
}

.status-down {
  background-color: #f3c0bd;
  color: #7d2a26;
}

.status-unknown {
  background-color: #e8e8e8;
  color: #5e5d5d;
}

.server-platform {
  font-size: 15px;
  font-weight: 600;
  color: #1e5696;
}

.details-toggle {
  margin-left: auto;
  padding: 4px 10px;
  border: 1px solid #d5d5d5;
  border-radius: 6px;
  background-color: #f8f8f8;
  color: #5e5d5d;
  font-size: 12px;
  cursor: pointer;
}

.details-toggle:hover {
  background-color: #eef2e4;
}

.server-facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 8px 18px;
  margin: 0;
}

.fact {
  display: flex;
  flex-direction: column;
  padding: 4px 0;
  border-bottom: 1px dashed #eeeeee;
}

.fact dt {
  font-size: 11px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: #5e5d5d;
}

.fact dd {
  margin: 2px 0 0;
  font-size: 14px;
  color: #333;
  word-break: break-word;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.chart-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 14px;
  margin-bottom: 24px;
}

.chart-title {
  margin: 0 0 8px;
  font-size: 15px;
  font-weight: 600;
  color: #333;
}

/* the frame, not the canvas, owns the height: this is what keeps a chart
   inside its card at every window size */
.chart-frame {
  position: relative;
  width: 100%;
  height: 240px;
}

.chart-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 240px;
  margin: 0;
  color: #8a8a8a;
  font-size: 13px;
}

.dashboard-spinner {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  z-index: 10;
}

.ehrspinner {
  position: fixed;
  top: 5%;
  right: 5%;
  transform: translate(-50%, -50%);
  z-index: 20;
}
</style>
