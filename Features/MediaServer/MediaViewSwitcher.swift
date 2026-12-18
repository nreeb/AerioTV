import SwiftUI

/// The views of the Movies and TV Shows tabs: For You, Library and Browse as text tabs (an
/// underline under the one showing on tvOS, a segmented control on iPhone and iPad), with the
/// holiday in season as a small outlined shortcut at the end. The shortcut opens Library with that
/// collection, so it is never shown as selected and only one tab is ever lit.
struct MediaViewSwitcher: View {
    @Binding var selected: MediaSubTab
    var season: SeasonalCollection?
    var onSeason: (SeasonalCollection) -> Void

    var body: some View {
        HStack(spacing: tabSpacing) {
            tabs
            Spacer(minLength: 0)
            if let season {
                Button { onSeason(season) } label: {
                    Text(BrowseCopy.seasonShortcut(emoji: season.emoji, label: season.label))
                        .font(chipFont)
                        .foregroundStyle(.secondary)
                        .padding(.horizontal, chipPadding)
                        .padding(.vertical, chipPadding / 2)
                        .overlay(Capsule().strokeBorder(Color.secondary.opacity(0.6), lineWidth: 1.5))
                }
                .buttonStyle(.plain)
                .accessibilityHint("Opens Library with this collection")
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

/// Tells the views row which collection filters the Movies library, so the holiday shortcut steps
/// aside while that collection's own chip is showing. Only the Library page's Movies list reports.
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
