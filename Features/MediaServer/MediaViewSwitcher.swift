import SwiftUI

/// The views of the Movies and TV Shows tabs: For You, Library and Browse as text tabs (an
/// underline under the one showing on tvOS, a segmented control on iPhone and iPad), with the
/// holiday in season as a small outlined shortcut at the end. The shortcut opens Library with that
/// collection; while it is the filter ([seasonOn]) the chip fills in with a cross and clears it.
struct MediaViewSwitcher: View {
    @Binding var selected: MediaSubTab
    var season: SeasonalCollection?
    var seasonOn: Bool = false
    /// Bumped when the holiday is picked from its Browse tile, so on tvOS the remote lands on its
    /// lit chip, the one that clears it.
    var focusSeason: Int = 0
    var onSeason: (SeasonalCollection) -> Void
    #if os(tvOS)
    @FocusState private var seasonFocused: Bool
    #endif

    var body: some View {
        HStack(spacing: tabSpacing) {
            tabs
            Spacer(minLength: 0)
            if let season {
                Button { onSeason(season) } label: {
                    Text(BrowseCopy.seasonShortcut(emoji: season.emoji, label: season.label, on: seasonOn))
                        .font(chipFont)
                        .foregroundStyle(seasonOn ? .primary : .secondary)
                        .padding(.horizontal, chipPadding)
                        .padding(.vertical, chipPadding / 2)
                        .background(Capsule().fill(seasonOn ? Color.accentColor.opacity(0.18) : .clear))
                        .overlay(Capsule().strokeBorder(seasonOn ? Color.accentColor : Color.secondary.opacity(0.6), lineWidth: 1.5))
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(seasonOn ? .isSelected : [])
                .accessibilityHint(seasonOn ? "Clears this collection" : "Opens Library with this collection")
                #if os(tvOS)
                .focused($seasonFocused)
                .onChange(of: focusSeason) { _, _ in
                    // After Library has replaced Browse and the focus engine has settled.
                    Task { @MainActor in
                        try? await Task.sleep(for: .milliseconds(300))
                        seasonFocused = true
                    }
                }
                #endif
            }
        }
    }

    @ViewBuilder private var tabs: some View {
        #if os(tvOS)
        ForEach(MediaSubTab.allCases, id: \.self) { tab in
            Button { selected = tab } label: {
                VStack(spacing: 6) {
                    Text(tab.rawValue)
                        .font(.headline)
                        .foregroundStyle(selected == tab ? .primary : .secondary)
                    Capsule()
                        .fill(selected == tab ? Color.accentColor : .clear)
                        .frame(height: 4)
                }
                .fixedSize()
                .padding(.horizontal, 6)
            }
            .buttonStyle(.plain)
            .accessibilityAddTraits(selected == tab ? .isSelected : [])
        }
        #else
        Picker("View", selection: $selected) {
            ForEach(MediaSubTab.allCases, id: \.self) { Text($0.rawValue).tag($0) }
        }
        .pickerStyle(.segmented)
        .labelsHidden()
        .fixedSize()
        #endif
    }

    #if os(tvOS)
    private var tabSpacing: CGFloat { 40 }
    private var chipFont: Font { .callout }
    private var chipPadding: CGFloat { 20 }
    #else
    private var tabSpacing: CGFloat { 12 }
    private var chipFont: Font { .footnote }
    private var chipPadding: CGFloat { 12 }
    #endif
}

/// Tells the views row which collection filters the Movies library, so the holiday shortcut can
/// show itself on and clear it. Only the Library page's Movies list reports.
struct ReportsLibraryCollection: ViewModifier {
    let active: SeasonalCollection?
    let enabled: Bool

    func body(content: Content) -> some View {
        content
            .onChange(of: active) { _, c in if enabled { MediaBrowsePick.shared.activeCollection = c } }
            .onAppear { if enabled { MediaBrowsePick.shared.activeCollection = active } }
            .onDisappear { if enabled { MediaBrowsePick.shared.activeCollection = nil } }
    }
}
