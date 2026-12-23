#ifdef WORKBENCH
//! The GZ tool with the tunnel kit swapped for the panel-UI version (GZ_TunnelSnapToolV2), so the two
//! HUDs can be compared side by side without touching the original tool.
//!
//! Everything else is inherited unchanged from GZ_Tool: the other kits (canal, dirt wall, cave, cable),
//! the kit switching (End), the settings (the attribute list below the tool, copied by Take) and all
//! events. Only the tunnel kit's strip is the new panel; pick "GZ V2" in the tool bar to try it.
[WorkbenchToolAttribute(name: "GZ V2", description: "The GZ tool with the tunnel kit of the panel UI (V2): same keys, same kits, new strip. Compare with the GZ tool.", awesomeFontCode: 0xF0AD)]
class GZ_ToolV2 : GZ_Tool
{
	//------------------------------------------------------------------------------------------------
	void GZ_ToolV2()
	{
		m_Tunnel = new GZ_TunnelSnapToolV2();
	}
}
#endif
