<template>
  <div class="app-container">
    <!-- Left Sidebar (Menu with Icons) -->
    <div class="rsidebar">
      <ul>
        <div class="ricons">
          <li v-for="(item, index) in menuItems" :key="index" @click="selectIcon(index)">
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
  </div>
</template>

<script>
import axios from 'axios';
import ehricon from "@/assets/ehr-icon.svg";
import templateicon from "@/assets/template-icon.svg";
import compositionicon from "@/assets/composition-icon.svg";
import aqlicon from "@/assets/aql-icon.svg";
import partyicon from "@/assets/party-icon.svg";
import PartyInfoModal from "@/components/PartyInfoModal.vue";
import { BACKEND_HOST } from '@/config';
import { clearAuth, getPlatform, getToken } from '@/auth';


export default {
  data() {
    return {
      // Icons on the Right Sidebar
      menuItems: [
        { label: 'EHR', iconType: "svg", icon: ehricon },
        { label: 'Template', iconType: "svg", icon: templateicon },
        { label: 'Composition', iconType: "svg", icon: compositionicon },
        { label: 'AQL', iconType: "svg", icon: aqlicon },
      ],
      // Party list (FerroEHR only)
      isPartyInfoVisible: false,
      partyData: [],
      partyError: null,
      isLoadingParty: false,
    };
  },
  components: {
    PartyInfoModal,
  },
  created() {
    // EHRbase exposes no demographic domain, so there is no party list to ask
    // for: the icon is only offered on a FerroEHR session.
    if (getPlatform() === 'ferroehr') {
      this.menuItems.push({ label: 'Party', iconType: "svg", icon: partyicon });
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
    // Select the icon from the right sidebar
    selectIcon(index) {
      switch (index) {
        case 0:
          this.openEHRInfo();
          break;
        case 1:
          this.openTemplateInfo();
          break;
        case 2:
          this.openCompositionInfo();
          break;
        case 3:
          this.openAQLInfo();
          break;
        case 4:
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

li.active {
  background-color: #dd1bad;
  color: white;
}

li.active i {
  font-weight: bold;
}

li a:hover {
  background-color: #1e5696;
}
</style>
