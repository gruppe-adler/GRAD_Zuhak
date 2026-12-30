//! Lets the Nutty Putty trap hold a character in place. SetDisableMovementControls() alone did not
//! stop the player, so the movement inputs are zeroed every frame before the controller reads them.
modded class SCR_CharacterControllerComponent
{
	protected bool m_bSP_Pinned;

	//------------------------------------------------------------------------------------------------
	void GZ_SetPinned(bool pinned)
	{
		m_bSP_Pinned = pinned;
	}

	//------------------------------------------------------------------------------------------------
	override void OnPrepareControls(IEntity owner, ActionManager am, float dt, bool player)
	{
		super.OnPrepareControls(owner, am, dt, player);

		if (!m_bSP_Pinned || !player)
			return;

		am.SetActionValue("CharacterForward", 0);
		am.SetActionValue("CharacterRight", 0);
		am.SetActionValue("CharacterJump", 0);
		am.SetActionValue("CharacterRoll", 0);
		am.SetActionValue("CharacterStanceModifier", 0);
		am.SetActionValue("CharacterStand", 0);
		am.SetActionValue("CharacterCrouch", 0);
		am.SetActionValue("CharacterProne", 0);
		am.SetActionValue("CharacterStandCrouchToggle", 0);
		am.SetActionValue("CharacterStandProneToggle", 0);
	}
}

//! Easter-egg trap for TT_Cave_Grotto_NuttyPutty: pins the player in place, escalates breathing,
//! fades the screen to black, shows the Nutty Putty diagram shortly before death, then kills.
[ComponentEditorProps(category: "EoH/Tunnels", description: "Kills players entering the Nutty Putty false birth canal trap zone")]
class GZ_NuttyPuttyTrapComponentClass : ScriptComponentClass
{
}

class GZ_NuttyPuttyTrapComponent : ScriptComponent
{
	[Attribute("-5.0 -3.5 4.2", UIWidgets.Coords, "Local-space centre of the kill zone inside the false birth canal")]
	protected vector m_vTrapLocalOffset;

	[Attribute("1.8", UIWidgets.EditBox, "Trigger radius in metres")]
	protected float m_fTrapRadius;

	[Attribute("30000", UIWidgets.EditBox, "Delay in ms after entering the pinch before killing the player (0 = instant)")]
	protected int m_iKillDelayMs;

	[Attribute("200", UIWidgets.EditBox, "Server check interval in ms")]
	protected int m_iCheckIntervalMs;

	[Attribute("", UIWidgets.ResourcePickerThumbnail, "Nutty Putty diagram texture (.edds) shown shortly before death", "edds")]
	protected ResourceName m_sDiagramTexture;

	//! Extra distance a trapped player must be moved (teleport etc.) before the trap lets go
	protected static const float RELEASE_MARGIN = 1.5;

	protected static ref array<GZ_NuttyPuttyTrapComponent> s_aActive = {};
	protected static ref array<Widget> s_aOverlays = {};
	protected static bool s_bServerTimer;
	protected static bool s_bLocalTimer;

	protected ref map<int, float> m_mEnteredAt = new map<int, float>();

	// Client-side panic/fade/overlay state
	protected float m_fLocalEnteredMs = -1.0;
	protected float m_fNextBreathMs = 0.0;
	protected bool m_bBreathInNext = true;
	protected bool m_bBreathEndPlayed = false;
	protected SCR_CharacterControllerComponent m_LockedController;

	protected Widget m_wOverlayRoot;
	protected ImageWidget m_wBlackFade;
	protected ImageWidget m_wDiagram;
	protected TextWidget m_wCaption;

	//------------------------------------------------------------------------------------------------
	static void ForgetWorld(bool worldGone = false)
	{
		ArmaReforgerScripted game = GetGame();
		if (game && game.GetCallqueue())
		{
			game.GetCallqueue().Remove(TickServerAll);
			game.GetCallqueue().Remove(TickLocalAll);
		}
		s_bServerTimer = false;
		s_bLocalTimer = false;

		// Workspace widgets survive play-world teardown; always remove them cleanly
		if (s_aOverlays)
		{
			foreach (Widget w : s_aOverlays)
			{
				if (w)
					w.RemoveFromHierarchy();
			}
			s_aOverlays.Clear();
		}

		if (s_aActive)
		{
			if (!worldGone)
			{
				foreach (GZ_NuttyPuttyTrapComponent trap : s_aActive)
				{
					if (!trap)
						continue;
					trap.UnlockMovement();
					trap.m_wOverlayRoot = null;
					trap.m_wBlackFade = null;
					trap.m_wDiagram = null;
					trap.m_wCaption = null;
					trap.m_fLocalEnteredMs = -1.0;
					trap.m_mEnteredAt.Clear();
				}
			}
			s_aActive.Clear();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected static void TickServerAll()
	{
		if (GZ_Play.Gone())
		{
			ForgetWorld(true);
			return;
		}

		for (int i = s_aActive.Count() - 1; i >= 0; i--)
		{
			GZ_NuttyPuttyTrapComponent trap = s_aActive[i];
			if (!trap)
			{
				s_aActive.Remove(i);
				continue;
			}
			trap.CheckTrapServer();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected static void TickLocalAll()
	{
		if (GZ_Play.Gone())
		{
			ForgetWorld(true);
			return;
		}

		for (int i = s_aActive.Count() - 1; i >= 0; i--)
		{
			GZ_NuttyPuttyTrapComponent trap = s_aActive[i];
			if (!trap)
			{
				s_aActive.Remove(i);
				continue;
			}
			trap.UpdateLocalEffects();
		}
	}

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);
		if (!GZ_Play.In(owner) || !GetGame().GetCallqueue())
			return;

		if (!s_aActive.Contains(this))
			s_aActive.Insert(this);

		if (!Replication.IsClient() && !s_bServerTimer)
		{
			s_bServerTimer = true;
			GetGame().GetCallqueue().CallLater(TickServerAll, Math.Max(50, m_iCheckIntervalMs), true);
		}

		if (!System.IsConsoleApp() && !s_bLocalTimer)
		{
			s_bLocalTimer = true;
			GetGame().GetCallqueue().CallLater(TickLocalAll, 50, true);
		}
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		s_aActive.RemoveItem(this);
		if (s_aActive.IsEmpty() && GetGame() && GetGame().GetCallqueue())
		{
			GetGame().GetCallqueue().Remove(TickServerAll);
			GetGame().GetCallqueue().Remove(TickLocalAll);
			s_bServerTimer = false;
			s_bLocalTimer = false;
		}
		UnlockMovement();
		DestroyOverlay();
		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected void CheckTrapServer()
	{
		IEntity owner = GetOwner();
		if (!owner)
			return;

		PlayerManager pm = GetGame().GetPlayerManager();
		if (!pm)
			return;

		vector trapWorld = owner.CoordToParent(m_vTrapLocalOffset);
		float nowMs = GetGame().GetWorld().GetWorldTime();

		array<int> players = {};
		pm.GetAllPlayers(players);
		foreach (int pid : players)
		{
			IEntity ent = pm.GetPlayerControlledEntity(pid);
			if (!ent)
			{
				m_mEnteredAt.Remove(pid);
				continue;
			}

			SCR_DamageManagerComponent dmg = SCR_DamageManagerComponent.GetDamageManager(ent);
			if (!dmg || dmg.GetState() == EDamageState.DESTROYED)
			{
				m_mEnteredAt.Remove(pid);
				continue;
			}

			vector pos = ent.GetOrigin();
			float distSq = vector.DistanceSq(pos, trapWorld);
			float radius = m_fTrapRadius;
			if (m_mEnteredAt.Contains(pid))
				radius += RELEASE_MARGIN;

			if (distSq <= radius * radius)
			{
				if (!m_mEnteredAt.Contains(pid))
					m_mEnteredAt.Set(pid, nowMs);

				float enteredMs = m_mEnteredAt.Get(pid);
				if ((nowMs - enteredMs) >= m_iKillDelayMs)
				{
					dmg.Kill(Instigator.CreateInstigator(ent));
					m_mEnteredAt.Remove(pid);
				}
			}
			else
			{
				m_mEnteredAt.Remove(pid);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void UpdateLocalEffects()
	{
		IEntity owner = GetOwner();
		if (!owner)
			return;

		IEntity localEnt = SCR_PlayerController.GetLocalControlledEntity();
		if (!localEnt)
		{
			ResetLocalState();
			return;
		}

		SCR_DamageManagerComponent dmg = SCR_DamageManagerComponent.GetDamageManager(localEnt);
		if (!dmg || dmg.GetState() == EDamageState.DESTROYED)
		{
			ResetLocalState();
			return;
		}

		vector trapWorld = owner.CoordToParent(m_vTrapLocalOffset);
		float distSq = vector.DistanceSq(localEnt.GetOrigin(), trapWorld);

		float radius = m_fTrapRadius;
		if (m_fLocalEnteredMs >= 0.0)
			radius += RELEASE_MARGIN;

		if (distSq > radius * radius)
		{
			ResetLocalState();
			return;
		}

		float nowMs = GetGame().GetWorld().GetWorldTime();
		if (m_fLocalEnteredMs < 0.0)
		{
			m_fLocalEnteredMs = nowMs;
			m_fNextBreathMs = nowMs;
			m_bBreathInNext = true;
			m_bBreathEndPlayed = false;
			EnsureOverlay();
		}

		LockMovement(localEnt);

		float delay = m_iKillDelayMs;
		if (delay < 1.0)
			delay = 1.0;

		float progress = Math.Clamp((nowMs - m_fLocalEnteredMs) / delay, 0.0, 1.0);

		UpdateBreathing(localEnt, nowMs, progress);
		UpdateOverlayVisuals(progress);
	}

	//------------------------------------------------------------------------------------------------
	protected void ResetLocalState()
	{
		if (m_fLocalEnteredMs >= 0.0)
		{
			m_fLocalEnteredMs = -1.0;
			m_bBreathEndPlayed = false;
			UnlockMovement();
			DestroyOverlay();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void LockMovement(IEntity charEnt)
	{
		ChimeraCharacter character = ChimeraCharacter.Cast(charEnt);
		if (!character)
			return;

		SCR_CharacterControllerComponent controller = SCR_CharacterControllerComponent.Cast(character.GetCharacterController());
		if (!controller)
			return;

		if (m_LockedController && m_LockedController != controller)
			UnlockMovement();

		m_LockedController = controller;
		controller.GZ_SetPinned(true);
	}

	//------------------------------------------------------------------------------------------------
	protected void UnlockMovement()
	{
		if (!m_LockedController)
			return;

		m_LockedController.GZ_SetPinned(false);
		m_LockedController = null;
	}

	//------------------------------------------------------------------------------------------------
	protected void UpdateBreathing(IEntity charEnt, float nowMs, float progress)
	{
		// Push vanilla breathing signals if available on the character
		SignalsManagerComponent sigMgr = SignalsManagerComponent.Cast(charEnt.FindComponent(SignalsManagerComponent));
		if (sigMgr)
		{
			int staminaSig = sigMgr.FindSignal("Stamina");
			if (staminaSig != -1)
				sigMgr.SetSignalValue(staminaSig, Math.Clamp(1.0 - progress, 0.0, 1.0));

			int exhaustionSig = sigMgr.FindSignal("Exhaustion");
			if (exhaustionSig != -1)
				sigMgr.SetSignalValue(exhaustionSig, progress);
		}

		SoundComponent soundComp = SoundComponent.Cast(charEnt.FindComponent(SoundComponent));
		if (!soundComp)
			return;

		if (progress >= 0.94)
		{
			if (!m_bBreathEndPlayed)
			{
				soundComp.SoundEvent("SOUND_BREATH_END");
				m_bBreathEndPlayed = true;
			}
			return;
		}

		if (nowMs >= m_fNextBreathMs)
		{
			if (m_bBreathInNext)
				soundComp.SoundEvent("SOUND_BREATH_IN");
			else
				soundComp.SoundEvent("SOUND_BREATH_OUT");

			m_bBreathInNext = !m_bBreathInNext;

			// Escalate breathing cadence from calm (1600 ms) to panic (400 ms)
			float intervalMs = Math.Lerp(1600.0, 400.0, Math.Clamp(progress / 0.9, 0.0, 1.0));
			m_fNextBreathMs = nowMs + intervalMs;
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void EnsureOverlay()
	{
		if (m_wOverlayRoot)
			return;

		WorkspaceWidget ws = GetGame().GetWorkspace();
		if (!ws)
			return;

		m_wOverlayRoot = ws.CreateWidget(WidgetType.FrameWidgetTypeID, WidgetFlags.VISIBLE, Color.White, 0);
		if (!m_wOverlayRoot)
			return;

		if (!s_aOverlays.Contains(m_wOverlayRoot))
			s_aOverlays.Insert(m_wOverlayRoot);

		FrameSlot.SetAnchorMin(m_wOverlayRoot, 0.0, 0.0);
		FrameSlot.SetAnchorMax(m_wOverlayRoot, 1.0, 1.0);
		FrameSlot.SetPos(m_wOverlayRoot, 0.0, 0.0);

		m_wBlackFade = ImageWidget.Cast(ws.CreateWidget(
			WidgetType.ImageWidgetTypeID,
			WidgetFlags.VISIBLE | WidgetFlags.STRETCH | WidgetFlags.BLEND,
			Color.FromRGBA(0, 0, 0, 0),
			0,
			m_wOverlayRoot
		));
		if (m_wBlackFade)
		{
			FrameSlot.SetAnchorMin(m_wBlackFade, 0.0, 0.0);
			FrameSlot.SetAnchorMax(m_wBlackFade, 1.0, 1.0);
			FrameSlot.SetPos(m_wBlackFade, 0.0, 0.0);
		}

		if (!m_sDiagramTexture.IsEmpty())
		{
			m_wDiagram = ImageWidget.Cast(ws.CreateWidget(
				WidgetType.ImageWidgetTypeID,
				WidgetFlags.VISIBLE | WidgetFlags.STRETCH | WidgetFlags.BLEND,
				Color.FromRGBA(255, 255, 255, 0),
				0,
				m_wOverlayRoot
			));
			if (m_wDiagram)
			{
				m_wDiagram.LoadImageTexture(0, m_sDiagramTexture);
				FrameSlot.SetAnchorMin(m_wDiagram, 0.5, 0.5);
				FrameSlot.SetAnchorMax(m_wDiagram, 0.5, 0.5);
				FrameSlot.SetAlignment(m_wDiagram, 0.5, 0.5);
				FrameSlot.SetPos(m_wDiagram, 0.0, -30.0);
				FrameSlot.SetSize(m_wDiagram, 656.0, 432.0);
			}
		}

		m_wCaption = TextWidget.Cast(ws.CreateWidget(
			WidgetType.TextWidgetTypeID,
			WidgetFlags.VISIBLE | WidgetFlags.BLEND | WidgetFlags.CENTER,
			Color.FromRGBA(230, 230, 230, 0),
			0,
			m_wOverlayRoot
		));
		if (m_wCaption)
		{
			m_wCaption.SetText("You die wedged upside-down. A true life lesson.");
			FrameSlot.SetAnchorMin(m_wCaption, 0.5, 0.5);
			FrameSlot.SetAnchorMax(m_wCaption, 0.5, 0.5);
			FrameSlot.SetAlignment(m_wCaption, 0.5, 0.0);
			FrameSlot.SetPos(m_wCaption, 0.0, 210.0);
			FrameSlot.SetSize(m_wCaption, 720.0, 90.0);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void UpdateOverlayVisuals(float progress)
	{
		if (m_wBlackFade)
		{
			float blackAlpha = Math.Clamp(progress / 0.9, 0.0, 1.0);
			m_wBlackFade.SetColor(new Color(0.0, 0.0, 0.0, blackAlpha));
		}

		// Show diagram & caption in the final ~30% of the countdown before death
		float infoAlpha = 0.0;
		if (progress >= 0.70)
			infoAlpha = Math.Clamp((progress - 0.70) / 0.10, 0.0, 1.0);

		if (m_wDiagram)
			m_wDiagram.SetColor(new Color(1.0, 1.0, 1.0, infoAlpha));

		if (m_wCaption)
			m_wCaption.SetColor(new Color(0.9, 0.9, 0.9, infoAlpha));
	}

	//------------------------------------------------------------------------------------------------
	protected void DestroyOverlay()
	{
		if (m_wOverlayRoot)
		{
			s_aOverlays.RemoveItem(m_wOverlayRoot);
			m_wOverlayRoot.RemoveFromHierarchy();
			m_wOverlayRoot = null;
			m_wBlackFade = null;
			m_wDiagram = null;
			m_wCaption = null;
		}
	}
}
