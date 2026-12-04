<template>
  <div class="app-container">
    <!-- Left Sidebar (Menu with Icons) -->
    <div class="rsidebar">
      <ul>
        <div class="ricons">
          <li v-for="(item, index) in menuItems" :key="index" :class="{ active: openPopups[item.name] }"
            @click="selectIcon(index)">
            <i :class="item.icon"></i>
            <img v-if="item.iconType === 'svg'" :src="item.icon" alt="icon" width="25" height="25" />
          </li>
        </div>
      </ul>
    </div>

    <!-- The party list belongs to the demographic domain, so it is read here
         rather than by every page: the popup behaves the same everywhere -->
    <PartyInfoModal v-if="isPartyInfoVisible" :isVisible="isPartyInfoVisible" :partyData="partyData"
      @close-party-modal="closePartyInfo" :isLoading="isLoadingParty" :error="partyError" />

    <!-- The three stored-definition popups (ADL 2 templates, ADL 1.4 and ADL 2
         archetypes) all show one list of ids, so they share one component.
         Each takes the next of the four staggered positions: the party popup
         restarts the cycle at 1, these continue with 2, 3 and 4. -->
    <DefinitionListModal v-for="(list, name) in definitionLists" :key="name"
      :isVisible="list.visible" :title="list.title" :items="list.items" :position="list.position"
      :isLoading="list.loading" :error="list.error"
      @close-list-modal="closeDefinitionList(name)" />
  </div>
</template>

<script>
import axios from 'axios';
import ehricon from "@/assets/ehr-icon.svg";
import compositionicon from "@/assets/composition-icon.svg";
import aqlicon from "@/assets/aql-icon.svg";
import partyicon from "@/assets/party-icon.svg";
// Both template popups carry their ADL version in the icon: the plain
// template glyph is left unlabelled for the left sidebar, where it names the
// page and not one of the two flavours.
import templateadl14icon from "@/assets/template-adl14-icon.svg";
import templateadl2icon from "@/assets/template-adl2-icon.svg";
import archetypeadl14icon from "@/assets/archetype-adl14-icon.svg";
import archetypeadl2icon from "@/assets/archetype-adl2-icon.svg";
import PartyInfoModal from "@/components/PartyInfoModal.vue";
import DefinitionListModal from "@/components/DefinitionListModal.vue";
import { BACKEND_HOST } from '@/config';
import { clearAuth, getPlatform, getToken } from '@/auth';


export default {
  data() {
    return {
      // Icons on the Right Sidebar
      menuItems: [
        { label: 'EHR', name: 'ehr', iconType: "svg", icon: ehricon },
        { label: 'Template', name: 'template', iconType: "svg", icon: templateadl14icon },
        { label: 'Composition', name: 'composition', iconType: "svg", icon: compositionicon },
        { label: 'AQL', name: 'aql', iconType: "svg", icon: aqlicon },
        // Both servers are asked for their ADL 2 templates: EHRbase declares
        // the endpoint and answers 501, and the popup shows that answer
        { label: 'Templates ADL2.0', name: 'templatesAdl2', iconType: "svg", icon: templateadl2icon },
      ],
      // Party list (FerroEHR only)
      isPartyInfoVisible: false,
      partyData: [],
      partyError: null,
      isLoadingParty: false,
      // Stored definitions (FerroEHR only, plus the ADL 2 template list that
      // lives in the base menu above). The lists have the same shape
      // - one id per row - so they share one state object, one fetch routine
      // and one modal component: `listKey` is the field the route answers with.
      // `position` is which of the four staggered screen spots the popup takes:
      // the cycle restarts after the four upper popups, party at 1 and these
      // at 2, 3 and 4, so no two of the new popups ever cover each other.
      definitionLists: {
        templatesAdl2: {
          title: 'Stored ADL2.0 templates:',
          url: '/rsidebar/templates-adl2',
          listKey: 'templates',
          position: 2,
          visible: false,
          loading: false,
          error: null,
          items: [],
        },
        archetypesAdl14: {
          title: 'Stored ADL 1.4 archetypes:',
          url: '/rsidebar/archetypes-adl14',
          listKey: 'archetypes',
          position: 3,
          visible: false,
          loading: false,
          error: null,
          items: [],
        },
        archetypesAdl2: {
          title: 'Stored ADL2.0 archetypes:',
          url: '/rsidebar/archetypes-adl2',
          listKey: 'archetypes',
          position: 4,
          visible: false,
          loading: false,
          error: null,
          items: [],
        },
      },
    };
  },
  props: {
    // The four upper popups are opened from here but belong to the page: the
    // page reads their data and closes them, so it hands their state back and
    // the icon can show which popup is on screen.
    ehrOpen: { type: Boolean, default: false },
    templateOpen: { type: Boolean, default: false },
    compositionOpen: { type: Boolean, default: false },
    aqlOpen: { type: Boolean, default: false },
  },
  components: {
    PartyInfoModal,
    DefinitionListModal,
  },
  computed: {
    // The icon of an open popup carries the green background: the four upper
    // popups report their state through the props above, the four FerroEHR
    // ones are opened and closed here. A name that is not open maps to false,
    // and its icon keeps no class.
    openPopups() {
      return {
        ehr: this.ehrOpen,
        template: this.templateOpen,
        composition: this.compositionOpen,
        aql: this.aqlOpen,
        party: this.isPartyInfoVisible,
        templatesAdl2: this.definitionLists.templatesAdl2.visible,
        archetypesAdl14: this.definitionLists.archetypesAdl14.visible,
        archetypesAdl2: this.definitionLists.archetypesAdl2.visible,
      };
    },
  },
  created() {
    // EHRbase exposes no demographic domain, so there is no party list to ask
    // for, and it stores no archetype: those icons are only offered on a
    // FerroEHR session. The ADL 2 template icon sits in the base menu: both
    // servers are asked, and EHRbase's 501 shows up in the popup.
    if (getPlatform() === 'ferroehr') {
      this.menuItems.push({ label: 'Party', name: 'party', iconType: "svg", icon: partyicon });
      this.menuItems.push({ label: 'Archetypes ADL1.4', name: 'archetypesAdl14', iconType: "svg", icon: archetypeadl14icon });
      this.menuItems.push({ label: 'Archetypes ADL2.0', name: 'archetypesAdl2', iconType: "svg", icon: archetypeadl2icon });
    }
  },
  methods: {
    openEHRInfo() {
      this.$emit("open-ehr-info");
    },
    openTemplateInfo() {
      this.$emit("open-template-info");
    },
    openCompositionInfo() {
      this.$emit("open-composition-info");
    },
    openAQLInfo() {
      this.$emit("open-aql-info");
    },
    // Select the icon from the right sidebar. The icon decides by name, not by
    // position: the FerroEHR-only icons are appended in created(), so a
    // position would mean a different icon per platform.
    selectIcon(index) {
      const item = this.menuItems[index];
      if (!item) {
        return;
      }
      if (this.definitionLists[item.name]) {
        this.openDefinitionList(item.name);
        return;
      }
      switch (item.name) {
        case 'ehr':
          this.openEHRInfo();
          break;
        case 'template':
          this.openTemplateInfo();
          break;
        case 'composition':
          this.openCompositionInfo();
          break;
        case 'aql':
          this.openAQLInfo();
          break;
        case 'party':
          this.openPartyInfo();
          break;
        default:
          break;
      }

    },
    //for party info modal
    togglePartyInfoModal() {
      this.isPartyInfoVisible = !this.isPartyInfoVisible;
    },
    async fetchPartyData() {
      if (!getToken()) {
        return;
      }
      try {
        this.isLoadingParty = true;
        this.partyError = null;
        const response = await axios.get(`http://${BACKEND_HOST}/rsidebar/parties`,
          { method: 'GET', headers: { 'Authorization': `Bearer ${getToken()}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw { response: { status: response.status, data: response.data } };
        }
        this.partyData = response.data.parties;
      } catch (error) {
        console.error("Error fetching parties:", error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return
          }
          // what the server actually said, so the popup is never left blank
          this.partyError = error.response.data?.parties?.detail
            ?? error.response.data?.detail
            ?? `HTTP ${error.response.status}`;
        } else {
          this.partyError = 'The openEHRTool server could not be reached';
        }
        this.partyData = [];
      }
      finally {
        this.isLoadingParty = false;
      }
      return this.partyData;
    },
    async openPartyInfo() {
      this.togglePartyInfoModal();
      if (this.isPartyInfoVisible) {
        try {
          this.partyData = await this.fetchPartyData();
        } catch (error) {
          console.error("Error loading partyData:", error);
        }
      }
    },
    closePartyInfo() {
      this.isPartyInfoVisible = false;
    },
    //for the stored-definition popups (ADL 2 templates, both archetype lists)
    toggleDefinitionList(name) {
      this.definitionLists[name].visible = !this.definitionLists[name].visible;
    },
    async fetchDefinitionList(name) {
      const list = this.definitionLists[name];
      if (!getToken()) {
        return;
      }
      try {
        list.loading = true;
        list.error = null;
        const response = await axios.get(`http://${BACKEND_HOST}${list.url}`,
          { method: 'GET', headers: { 'Authorization': `Bearer ${getToken()}` }, timeout: 2000000 });
        if (response.status != 200) {
          throw { response: { status: response.status, data: response.data } };
        }
        list.items = response.data[list.listKey] || [];
      } catch (error) {
        console.error(`Error fetching ${name}:`, error);
        if (error?.response?.status) {
          if (error.response.status === 401) {
            console.error("Unauthorized access. Please login again.");
            this.logout();
            return
          }
          // what the server actually said, so the popup is never left blank
          list.error = error.response.data?.[list.listKey]?.detail
            ?? error.response.data?.detail
            ?? `HTTP ${error.response.status}`;
        } else {
          list.error = 'The openEHRTool server could not be reached';
        }
        list.items = [];
      }
      finally {
        list.loading = false;
      }
      return list.items;
    },
    async openDefinitionList(name) {
      this.toggleDefinitionList(name);
      if (this.definitionLists[name].visible) {
        try {
          await this.fetchDefinitionList(name);
        } catch (error) {
          console.error(`Error loading ${name}:`, error);
        }
      }
    },
    closeDefinitionList(name) {
      this.definitionLists[name].visible = false;
    },
    logout() {
      // Invalidate the backend session (fire and forget)
      const token = getToken();
      if (token) {
        try {
          const req = axios.post(`http://${BACKEND_HOST}/auth/logout`, null, {
            headers: { 'Authorization': `Bearer ${token}` },
          });
          if (req && typeof req.catch === 'function') {
            req.catch(() => { });
          }
        } catch (error) {
          // ignore: the local cleanup below is what matters
        }
      }
      clearAuth();
      this.$router.push("/login");
    },
  },
};
</script>

<style scoped>
.app-container {
  display: flex;
  height: 100vh;
}

.rsidebar {
  position: fixed;
  /* Fix sidebar position */
  top: 0;
  right: 0;
  width: 40px;
  background: #5e5d5d;
  color: white;
  padding: 5px;
  height: 100vh;
  /* Ensures the sidebar spans the full height of the screen */
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  /* Pushes top-icons to the top and bottom-icons to the bottom */
  /* padding-top: 20px; */
  overflow-y: auto;
  z-index: 10;
}

.rsidebar ul {
  list-style-type: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  /* flex-grow: 1; */
  align-items: center;
  justify-content: center;
}

.rsidebar li {
  cursor: pointer;
  margin-bottom: 20px;
  margin-top: 20px;
  text-align: center;
  padding: 0px;
}

.rsidebar i {
  margin-left: 3px;
}

/* The same green the left sidebar puts behind the icon of the page you are
   on: here it goes behind the icon whose popup is open, so the popup on
   screen and the icon that opened it read as one thing. */
.rsidebar li.active {
  background-color: #bad489;
}

li a:hover {
  background-color: #1e5696;
}
</style>
